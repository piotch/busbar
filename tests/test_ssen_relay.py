import base64
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request

from busbar import capture_catalogue as capture
from busbar import ssen_relay as relay
from busbar import ssen_relay_handler as handler

ARN = "arn:aws:lambda:eu-west-2:123456789012:function:ssen-relay"
RDF = b'''<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
xmlns:dcat="http://www.w3.org/ns/dcat#">
<dcat:Catalog rdf:about="https://source.example/catalog"/>
<dcat:Dataset rdf:about="https://source.example/dataset"/>
</rdf:RDF>'''


class RelayTests(unittest.TestCase):
    def result(self, **overrides):
        return dict(schema_version=1, status=200, final_url=handler.SOURCE,
                    headers={"Content-Type": "application/rdf+xml"},
                    body_base64=base64.b64encode(RDF).decode()) | overrides

    def fetch(self, data, function_error=False, source=handler.SOURCE):
        client = Mock()
        stream = BytesIO(json.dumps(data).encode())
        response = {"StatusCode": 200, "Payload": stream}
        if function_error:
            response["FunctionError"] = "Unhandled"
        client.invoke.return_value = response
        # Also works in the core-only wheel test environment without boto3.
        modules = {
            "boto3": SimpleNamespace(client=Mock(return_value=client)),
            "botocore": SimpleNamespace(),
            "botocore.config": SimpleNamespace(Config=lambda **kwargs: kwargs),
        }
        with patch.dict(sys.modules, modules):
            try:
                return relay.fetch(source, ARN)
            finally:
                self.assertTrue(stream.closed)
                self.assertEqual(json.loads(client.invoke.call_args.kwargs["Payload"]), {"url": source})

    def test_opt_in_and_host_specific_routing(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(relay.relay_for(handler.SOURCE))
        with patch.dict(os.environ, BUSBAR_SSEN_RELAY_FUNCTION=ARN):
            self.assertEqual(relay.relay_for(handler.SOURCE), ARN)
            self.assertIsNone(relay.relay_for("https://other.example/catalog.rdf"))
        with patch.dict(os.environ, BUSBAR_SSEN_RELAY_FUNCTION=ARN.replace("eu-west-2", "us-east-1")):
            with self.assertRaises(ValueError):
                relay.relay_for(handler.SOURCE)

    def test_nged_routing_is_independently_opt_in(self):
        sources = [(handler.SOURCE, "BUSBAR_SSEN_RELAY_FUNCTION"),
                   (handler.NGED_SOURCE, "BUSBAR_NGED_RELAY_FUNCTION")]
        for source, variable in sources:
            other = next(url for url, name in sources if name != variable)
            with self.subTest(source=source):
                with patch.dict(os.environ, {}, clear=True):
                    self.assertIsNone(relay.relay_for(source))
                with patch.dict(os.environ, {variable: ARN}, clear=True):
                    self.assertEqual(relay.relay_for(source), ARN)
                    self.assertEqual(relay.relay_for(source + "?page=2"), ARN)
                    self.assertIsNone(relay.relay_for(other))
                    self.assertIsNone(relay.relay_for("https://other.example/catalog.rdf"))
                with patch.dict(os.environ, {variable: ARN.replace("eu-west-2", "us-east-1")}, clear=True):
                    with self.assertRaises(ValueError):
                        relay.relay_for(source)

    def test_both_sources_can_use_the_existing_function(self):
        with patch.dict(os.environ, {"BUSBAR_SSEN_RELAY_FUNCTION": ARN,
                                     "BUSBAR_NGED_RELAY_FUNCTION": ARN}, clear=True):
            self.assertEqual(relay.relay_for(handler.SOURCE), ARN)
            self.assertEqual(relay.relay_for(handler.NGED_SOURCE), ARN)

    def test_endpoint_allowlist(self):
        for source in (handler.SOURCE, handler.NGED_SOURCE):
            handler.validate_url(source)
            handler.validate_url(source + "?page=2")
            host = source.split("/")[2]
            for url in [source.replace("https://", "http://"),
                        source.replace(host, host + ".evil.test"),
                        source.replace(host, "user@" + host),
                        source.replace(host, host + ":443"),
                        source.replace("/catalog.rdf", "/private"),
                        source + "?url=http://169.254.169.254",
                        source + "?page=0",
                        source + "?page=-1",
                        source + "?page=",
                        source + "?page=2&page=3",
                        source + "?page=2&other=1",
                        source + "#fragment"]:
                with self.subTest(url=url), self.assertRaises(ValueError):
                    handler.validate_url(url)

    def test_redirect_rejected_before_request(self):
        with self.assertRaises(ValueError):
            handler.SafeRedirect().redirect_request(
                None, None, 302, "", {}, "https://evil.example/")

    def test_redirects_stay_on_the_requested_source(self):
        for source in (handler.SOURCE, handler.NGED_SOURCE):
            other = handler.NGED_SOURCE if source == handler.SOURCE else handler.SOURCE
            request = Request(source)
            redirected = handler.SafeRedirect().redirect_request(
                request, None, 302, "", {}, source + "?page=2")
            self.assertEqual(redirected.full_url, source + "?page=2")
            for target in [other, "https://evil.example/catalog.rdf"]:
                with self.subTest(source=source, target=target), self.assertRaises(ValueError):
                    handler.SafeRedirect().redirect_request(request, None, 302, "", {}, target)

    def test_handler_preserves_bytes_and_headers(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.code = 200
        response.url = handler.SOURCE
        response.headers = {"Content-Type": "application/rdf+xml", "ETag": "test"}
        response.read.return_value = RDF
        with patch.object(handler, "build_opener") as opener:
            opener.return_value.open.return_value = response
            data = handler.lambda_handler({}, None)
        self.assertEqual(base64.b64decode(data["body_base64"]), RDF)
        self.assertEqual(data["headers"]["ETag"], "test")
        response.read.return_value = b"x" * (handler.MAX_BYTES + 1)
        with patch.object(handler, "build_opener") as opener:
            opener.return_value.open.return_value = response
            with self.assertRaises(ValueError):
                handler.lambda_handler({}, None)

    def test_handler_fetches_nged_pages(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.code = 200
        response.url = handler.NGED_SOURCE + "?page=2"
        response.headers = {"Content-Type": "application/rdf+xml"}
        response.read.return_value = RDF
        with patch.object(handler, "build_opener") as opener:
            opener.return_value.open.return_value = response
            data = handler.lambda_handler({"url": response.url}, None)
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, response.url)
        self.assertEqual(data["final_url"], response.url)
        self.assertEqual(base64.b64decode(data["body_base64"]), RDF)

    def test_handler_rejects_cross_source_final_url(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.url = handler.NGED_SOURCE
        response.read.return_value = RDF
        with patch.object(handler, "build_opener") as opener:
            opener.return_value.open.return_value = response
            with self.assertRaises(ValueError):
                handler.lambda_handler({"url": handler.SOURCE}, None)

    def test_client_preserves_bytes(self):
        for source in (handler.SOURCE, handler.NGED_SOURCE):
            with self.subTest(source=source), self.fetch(self.result(final_url=source), source=source) as response:
                self.assertEqual(response.read(), RDF)
                self.assertEqual(response.status, 200)

    def test_client_rejects_unallowlisted_request_before_invoking_lambda(self):
        client_factory = Mock()
        with patch.dict(sys.modules, {"boto3": SimpleNamespace(client=client_factory)}):
            with self.assertRaises(ValueError):
                relay.fetch("https://evil.example/catalog.rdf", ARN)
        client_factory.assert_not_called()

    def test_client_rejects_cross_source_final_url(self):
        with self.assertRaises(ValueError):
            self.fetch(self.result(final_url=handler.NGED_SOURCE))
        with self.assertRaises(ValueError):
            self.fetch(self.result(final_url=handler.SOURCE), source=handler.NGED_SOURCE)

    def test_client_rejects_errors_and_bad_payload(self):
        data = self.result()
        data["status"] = 403
        with self.assertRaises(HTTPError) as error:
            self.fetch(data)
        self.assertEqual(error.exception.code, 403)
        with self.assertRaises(RuntimeError):
            self.fetch({}, function_error=True)
        data = self.result()
        data["body_base64"] = "!!!"
        with self.assertRaises(ValueError):
            self.fetch(data)

    def test_nged_pagination_uses_the_relay_for_every_page(self):
        graph, hashes = capture.load_declarations()
        spec = capture.DEFAULT_SPEC.replace("/ukpn/", "/nged/")
        first = RDF.replace(b'</rdf:RDF>', b'''<rdf:Description rdf:about="https://source.example/catalog"
xmlns:hydra="http://www.w3.org/ns/hydra/core#">
<hydra:nextPage rdf:resource="https://ignored.example/catalog.rdf?page=2"/>
</rdf:Description></rdf:RDF>''')
        second = RDF.replace(b"/dataset", b"/dataset-two")
        pages = [relay.RelayResponse(first, self.result(final_url=handler.NGED_SOURCE)),
                 relay.RelayResponse(second, self.result(final_url=handler.NGED_SOURCE + "?page=2"))]
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"BUSBAR_NGED_RELAY_FUNCTION": ARN}, clear=True), \
                 patch.object(capture, "fetch_via_relay", side_effect=pages) as fetched, \
                 patch.object(capture, "urlopen") as direct:
                record, _ = capture.capture(graph, hashes, spec, Path(directory))
            direct.assert_not_called()
            self.assertEqual([call.args for call in fetched.call_args_list], [
                (handler.NGED_SOURCE, ARN), (handler.NGED_SOURCE + "?page=2", ARN)])
            self.assertEqual(record["status"], "success")
            self.assertEqual(record["dataset_count"], 2)
            self.assertEqual(record["artifact_kind"], "rdf-page-union")
            self.assertEqual(len(record["pages"]), 2)
            for page, expected in zip(record["pages"], [first, second]):
                self.assertEqual((Path(directory) / page["artifact_path"]).read_bytes(), expected)

    def test_nged_capture_preserves_provenance_without_direct_fallback(self):
        graph, hashes = capture.load_declarations()
        spec = capture.DEFAULT_SPEC.replace("/ukpn/", "/nged/")
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"BUSBAR_NGED_RELAY_FUNCTION": ARN}, clear=True), \
                 patch.object(capture, "fetch_via_relay",
                              return_value=relay.RelayResponse(RDF, self.result(final_url=handler.NGED_SOURCE))) as fetched, \
                 patch.object(capture, "urlopen") as direct:
                record, _ = capture.capture(graph, hashes, spec, Path(directory))
            fetched.assert_called_once_with(handler.NGED_SOURCE, ARN)
            direct.assert_not_called()
            self.assertEqual(record["status"], "success")
            self.assertEqual(record["source_url"], handler.NGED_SOURCE)
            self.assertEqual(record["acquisition"]["function_arn"], ARN)
            self.assertEqual((Path(directory) / record["artifact_path"]).read_bytes(), RDF)
            with patch.dict(os.environ, {"BUSBAR_NGED_RELAY_FUNCTION": ARN}, clear=True), \
                 patch.object(capture, "fetch_via_relay", side_effect=RuntimeError("failed")), \
                 patch.object(capture, "urlopen") as direct:
                failed, _ = capture.capture(graph, hashes, spec, Path(directory))
            direct.assert_not_called()
            self.assertEqual(failed["status"], "failed")
            self.assertEqual(failed["acquisition"]["transport"], "aws-lambda")
            self.assertNotIn("dataset_count", failed)

    def test_capture_archives_relay_bytes_and_provenance(self):
        graph, hashes = capture.load_declarations()
        spec = capture.DEFAULT_SPEC.replace("/ukpn/", "/ssen/")
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, BUSBAR_SSEN_RELAY_FUNCTION=ARN), \
                 patch.object(capture, "fetch_via_relay",
                              return_value=relay.RelayResponse(RDF, self.result())), \
                 patch.object(capture, "urlopen") as direct:
                record, _ = capture.capture(graph, hashes, spec, Path(directory))
            direct.assert_not_called()
            self.assertEqual(record["status"], "success")
            self.assertEqual(record["source_url"], handler.SOURCE)
            self.assertEqual(record["acquisition"]["region"], "eu-west-2")
            self.assertEqual((Path(directory) / record["artifact_path"]).read_bytes(), RDF)
            with patch.dict(os.environ, BUSBAR_SSEN_RELAY_FUNCTION=ARN), \
                 patch.object(capture, "fetch_via_relay", side_effect=RuntimeError("failed")), \
                 patch.object(capture, "urlopen") as direct:
                failed, _ = capture.capture(graph, hashes, spec, Path(directory))
            direct.assert_not_called()
            self.assertEqual(failed["status"], "failed")
            self.assertNotIn("dataset_count", failed)
            self.assertEqual(failed["acquisition"]["transport"], "aws-lambda")
