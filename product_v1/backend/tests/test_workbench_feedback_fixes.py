"""Regression tests for the 2026-10-30 workbench feedback fixes.

Covers: image-only documents no longer fail the main flow with an English
error, text documents still start a run, owner-only delete of evidence and
cases (with the deletion itself audited), the real evidence-pack export, and
audit coverage for login / case create / evidence upload / run start.
"""
import io
import json
import zipfile

from PIL import Image

from test_accounts_ingestion import accounts, upload_files


def make_png():
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), "white").save(buf, "PNG")
    return buf.getvalue()


def upload_doc(client, case, name, data, mime):
    response = client.post(f"/v1/cases/{case}/documents", files={"file": (name, data, mime)})
    assert response.status_code == 201, response.text
    return response.json()


def parse_doc(client, case, doc_id):
    response = client.post(f"/v1/cases/{case}/documents/{doc_id}/parse-next", json={"pages": 3})
    assert response.status_code == 200, response.text


def audit_actions(workspace, owner):
    return {e["action"] for e in workspace.operation_events(owner)}


def test_image_only_document_start_run_fails_in_chinese_not_english(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Screenshot case"}).json()["id"]
    doc = upload_doc(alice, case, "chat.png", make_png(), "image/png")
    parse_doc(alice, case, doc["id"])
    response = alice.post(f"/v1/cases/{case}/analysis/runs", json={"document_ids": [doc["id"]]})
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert "No transcripts" not in detail
    assert "只有图片" in detail and "人工转录" in detail
    assert alice.get(f"/v1/cases/{case}/analysis/runs").json() == []


def test_no_document_selected_start_run_message(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Empty run"}).json()["id"]
    response = alice.post(f"/v1/cases/{case}/analysis/runs", json={"document_ids": []})
    assert response.status_code == 409
    assert "未选择任何资料" in response.json()["detail"]


def test_text_document_start_run_still_succeeds(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Text case"}).json()["id"]
    doc = upload_doc(alice, case, "notes.txt", "真实原文 金额 520 元。".encode(), "text/plain")
    parse_doc(alice, case, doc["id"])
    response = alice.post(f"/v1/cases/{case}/analysis/runs", json={"document_ids": [doc["id"]]})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "WAITING_REVIEW"
    assert "analysis.run.started" in audit_actions(w, "alice")


def test_evidence_delete_removes_item_and_keeps_audit(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Delete evidence"}).json()["id"]
    uploaded = alice.post(f"/v1/cases/{case}/evidence/batch", files=upload_files()).json()
    assert uploaded["uploaded"] == 2
    first = uploaded["results"][0]["evidence"]
    # A viewer may read but not delete.
    alice.put(f"/v1/cases/{case}/members", json={"username": "bob", "role": "viewer"})
    assert bob.delete(f"/v1/cases/{case}/evidence/{first['id']}").status_code == 403
    assert alice.delete(f"/v1/cases/{case}/evidence/{first['id']}").status_code == 200
    remaining = alice.get(f"/v1/cases/{case}/evidence").json()
    assert [e["id"] for e in remaining] != [first["id"]]
    assert all(e["id"] != first["id"] for e in remaining)
    assert "evidence.deleted" in audit_actions(w, "alice")
    assert alice.delete(f"/v1/cases/{case}/evidence/{first['id']}").status_code == 404


def test_case_delete_removes_case_and_keeps_delete_audit(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Delete me"}).json()["id"]
    alice.post(f"/v1/cases/{case}/evidence/batch", files=upload_files())
    assert bob.delete(f"/v1/cases/{case}").status_code == 404
    assert alice.delete(f"/v1/cases/{case}").status_code == 200
    assert alice.get(f"/v1/cases/{case}").status_code == 404
    assert alice.get(f"/v1/cases/{case}/evidence").status_code == 404
    assert "case.deleted" in audit_actions(w, "alice")


def test_document_delete_removes_document(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Delete document"}).json()["id"]
    doc = upload_doc(alice, case, "notes.txt", "真实原文。".encode(), "text/plain")
    assert alice.delete(f"/v1/cases/{case}/documents/{doc['id']}").status_code == 200
    assert alice.get(f"/v1/cases/{case}/documents").json() == []
    assert "document.deleted" in audit_actions(w, "alice")


def test_evidence_pack_export_contains_manifest_and_audit(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Export case"}).json()["id"]
    uploaded = alice.post(f"/v1/cases/{case}/evidence/batch", files=upload_files()).json()
    assert uploaded["uploaded"] == 2
    response = alice.get(f"/v1/cases/{case}/evidence-pack")
    assert response.status_code == 200, response.text
    assert "attachment" in response.headers["content-disposition"]
    assert "evidence.deleted" not in audit_actions(w, "alice")
    pack = zipfile.ZipFile(io.BytesIO(response.content))
    names = pack.namelist()
    assert "case.json" in names and "manifest.json" in names and "audit.json" in names
    manifest = json.loads(pack.read("manifest.json"))
    assert manifest["case_id"] == case and manifest["evidence_count"] == 2
    uploaded_sha = {e["evidence"]["sha256"] for e in uploaded["results"]}
    assert {f["sha256"] for f in manifest["files"]} == uploaded_sha
    for entry in manifest["files"]:
        assert pack.read(entry["path"]) is not None
    audit = json.loads(pack.read("audit.json"))
    assert {"case.created", "evidence.uploaded"} <= {e["action"] for e in audit}
    assert "evidence_pack.exported" in audit_actions(w, "alice")


def test_audit_covers_login_case_create_and_upload(accounts):
    w, admin, alice, bob = accounts
    actions = audit_actions(w, "alice")
    assert "auth.login" in actions
    case = alice.post("/v1/cases", json={"title": "Audited"}).json()["id"]
    assert "case.created" in audit_actions(w, "alice")
    alice.post(f"/v1/cases/{case}/evidence/batch", files=upload_files())
    assert "evidence.uploaded" in audit_actions(w, "alice")


def test_uploaded_evidence_carries_provenance(accounts):
    w, admin, alice, bob = accounts
    case = alice.post("/v1/cases", json={"title": "Provenance"}).json()["id"]
    uploaded = alice.post(f"/v1/cases/{case}/evidence/batch", files=upload_files()).json()
    item = uploaded["results"][0]["evidence"]
    assert item["uploaded_by"] == "alice"
    assert item["uploaded_at"]
    assert item["sha256"]
