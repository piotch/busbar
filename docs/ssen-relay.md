# London catalogue relay (SSEN and NGED)

SSEN returned 403 from GitHub-hosted capture runners but 200 from a London Lambda.
NGED returned 403 from the acquisition VM but 200 from a UK laptop using the same
request headers, consistent with network/IP filtering (not proof of a UK-only
policy). The optional relay changes transport, not ontology declarations.

Only these exact HTTPS catalogue endpoints are allowed, each optionally with one
positive integer `page` query parameter:

- `https://data-api.ssen.co.uk/catalog.rdf`
- `https://connecteddata.nationalgrid.co.uk/catalog.rdf`

Redirects must stay on the requested source and the allowlisted catalogue path.
There is no public endpoint or arbitrary-URL proxy. The existing stack, module
names and `BUSBAR_SSEN_*` settings remain compatible; NGED has a separate opt-in
variable and can use the same Lambda ARN, invocation role and VM credentials.

## Deploy from London CloudShell

These commands **create billable AWS resources**: a Lambda, execution role,
GitHub invocation role, log group and (unless supplied) GitHub OIDC provider.
SAM also creates/uses a deployment S3 bucket. No VPC/NAT gateway is needed.

Use the intended workload account, not the organization management account.
The deploying identity needs CloudFormation, Lambda, IAM, logs and deployment
S3 permissions. Check the repository's default branch; the trust policy allows
only the exact configured repository and branch, not pull requests or forks.

Get the checkout containing these changes into CloudShell (push your branch first,
then clone and check it out, or upload a source archive). From its root:

```bash
aws sts get-caller-identity
sam --version
sam validate --template-file ops/ssen-relay/template.yaml --region eu-west-2
sam deploy --guided \
  --template-file ops/ssen-relay/template.yaml \
  --stack-name busbar-ssen-relay \
  --region eu-west-2 \
  --capabilities CAPABILITY_IAM
```

No build is necessary: this handler uses only Python's standard library.
If SAM isn't installed in CloudShell, follow the
[AWS SAM installation guide](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html).
For a working local login, append `--profile busbar` to deployment commands.

Guided deployment:
- Region: **eu-west-2** (the template itself does not enforce the region).
- GitHubSubjectPrefix: `repo:piotch@5766816/busbar@1400768869` for this repository;
  branch: your trusted default branch (default `main`).
- Confirm the exact prefix with
  `gh api repos/piotch/busbar/actions/oidc/customization/sub` on your Mac.
  This repository uses immutable subjects containing owner/repository IDs, not
  the legacy `repo:piotch/busbar` prefix. For another repository, use its returned
  `sub_claim_prefix` (or `repo:OWNER/REPO` if it uses legacy default subjects).
- Confirm the change set before execution.
- Allow SAM to create IAM roles; no public invocation is required.
- Save configuration locally if desired; generated SAM configuration is ignored.

If this account already has a GitHub OIDC provider, supply its ARN through
`ExistingGitHubOidcProviderArn`; AWS permits only one provider for that URL.
Do not delete an existing provider used by other applications.

The handler is deployed from `src/busbar/` but imports no package dependencies.
No reserved concurrency is configured, so the function uses the account's shared
concurrency quota (compatible with small new-account quotas).

For an existing stack, review the change set before executing an update. A
code-only relay rollout should modify only the existing Lambda code, preserving
its ARN and invocation permissions. Older deployed templates may have different
OIDC parameter names; do not accidentally change IAM trust or replace shared
resources merely to update this allowlist. Retain the previous code/template for
rollback and record the deployed source commit and code checksum.

If the change set includes an unwanted IAM update, discard it rather than
executing it for a code-only change. A revision-guarded Lambda
`update-function-code` can update the existing function with a ZIP containing
`ssen_relay_handler.py` at its root. Back up the previous code first and verify
the resulting `CodeSha256`. This does not update CloudFormation's code artifact
reference: a later SAM deployment must package the updated handler, or it may
restore older code. No source opt-in should be enabled before its relay and
collector versions are compatible.

## Test before enabling GitHub

Read the CloudFormation stack outputs:

```bash
aws cloudformation describe-stacks --stack-name busbar-ssen-relay \
  --region eu-west-2 --query 'Stacks[0].Outputs'
```

Use the returned RelayFunctionArn. The empty payload remains a backwards-compatible
SSEN request; test NGED with an explicit URL as well:

```bash
aws lambda invoke --region eu-west-2 \
  --function-name '<RelayFunctionArn>' \
  --cli-binary-format raw-in-base64-out --payload '{}' /tmp/ssen-relay.json
aws lambda invoke --region eu-west-2 \
  --function-name '<RelayFunctionArn>' \
  --cli-binary-format raw-in-base64-out \
  --payload '{"url":"https://connecteddata.nationalgrid.co.uk/catalog.rdf"}' \
  /tmp/nged-relay.json
python3 - <<'PY'
import base64, json
from pathlib import Path
for source in ('ssen', 'nged'):
    r = json.loads(Path(f'/tmp/{source}-relay.json').read_text())
    print(source, "upstream HTTP:", r["status"])
    print(source, "bytes:", len(base64.b64decode(r["body_base64"], validate=True)))
PY
```

Expect upstream HTTP 200 for both sources (response sizes differ). Lambda
Invoke's own StatusCode 200 alone does not establish upstream success; check
FunctionError and the response payload. Test pagination too before relying on a
full collection, rather than assuming that a successful first page is complete.

## Enable GitHub

Set repository **Actions variables**, not secrets:
- `BUSBAR_SSEN_RELAY_FUNCTION`: RelayFunctionArn output, to opt SSEN in.
- `BUSBAR_NGED_RELAY_FUNCTION`: the same RelayFunctionArn, to opt NGED in.
- `BUSBAR_SSEN_RELAY_ROLE_ARN`: GitHubRoleArn output (shared by both sources).
- `BUSBAR_SSEN_RELAY_ACCOUNT_ID`: deploying AWS account's 12-digit ID.

Either source can be enabled independently. The observation job requests an OIDC
token when either source is configured and assumes the existing invocation role.
Validation/PR jobs do not receive AWS credentials. The role can only invoke this
one function. Existing Hetzner bucket credentials remain independent.

Run the catalogue-observations workflow manually on the trusted branch and
inspect each opted-in source's result. Authentication failure stops the job;
relay failure records a failed acquisition, without silently falling back to
GitHub's network.

## Local behaviour and provenance

Each source stays direct unless its own `BUSBAR_*_RELAY_FUNCTION` is set. With
neither source opted in, direct fetches need no AWS SDK. For explicitly relayed
local captures, establish AWS credentials first, then:

```bash
AWS_PROFILE=busbar BUSBAR_SSEN_RELAY_FUNCTION='<RelayFunctionArn>' \
  uv run --extra s3 busbar capture \
  --spec https://busbar.example/id/grid/uk/dno/ssen/catalogue/captures/dcat
AWS_PROFILE=busbar BUSBAR_NGED_RELAY_FUNCTION='<RelayFunctionArn>' \
  uv run --extra s3 busbar capture \
  --spec https://busbar.example/id/grid/uk/dno/nged/catalogue/captures/dcat
```

On the VM, put the source opt-in variable(s) in `/etc/busbar/catalogues.env` along
with host-side AWS authentication; the collector cannot reuse GitHub OIDC.
The same narrowly scoped `lambda:InvokeFunction` permission for this one function
covers both endpoints. No new IAM permission, function or public URL is needed.
Deploy the updated Lambda handler before enabling NGED routing in a collector
release that supports `BUSBAR_NGED_RELAY_FUNCTION`. The deployed source capture
must still verify all pages, counts and archive persistence during handover.

The existing optional `s3` extra supplies boto3; capture does not load `.env`.
Original source/final URLs, status, selected response headers and exact body bytes
are preserved. The manifest's `acquisition` records Lambda transport, region and
function ARN, including failed invocations. Existing RDF exports retain their
source provenance; transport details are available in the JSON manifest.

Responses are limited to **4 MiB per page**, leaving room for base64 and metadata
under Lambda's 6 MB synchronous response limit. Oversized responses fail visibly.
There is no public proxy, arbitrary URL fetching, data-bucket access, or stored
GitHub AWS access key.

## Costs and removal

Invocation volume is tiny, but billing still applies to Lambda, logs and deployment
storage. Set a budget alert (not a hard spending cap). Logs retain 14 days.

To disable routing for a source, remove its `BUSBAR_SSEN_RELAY_FUNCTION` or
`BUSBAR_NGED_RELAY_FUNCTION` variable (or the corresponding VM environment entry).
Disabling one source does not affect the other.
Remove the SAM stack with `sam delete --stack-name busbar-ssen-relay --region eu-west-2`.
Review deletion prompts and shared OIDC-provider dependencies first. Delete the
manual `busbar-ssen-test` function separately after the managed relay succeeds.
