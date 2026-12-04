"""The whole run on the two demo deliveries: the good one publishes; the bad one is blocked for exactly its five faults,
with an alert, and the webhook is only called when one is configured."""
import datetime as dt
import sys
from pathlib import Path

import pytest

from dqc import run

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "demo"))

import make_data  # noqa: E402

AS_OF = "2026-12-04"


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo")
    files = make_data.good()
    for name, content in (("good", files), ("bad", make_data.bad(files))):
        for file, (header, rows) in content.items():
            make_data.write(folder / name, file, header, rows)
    return folder


def test_the_good_delivery_publishes(demo, tmp_path):
    assert run.main([str(ROOT / "contracts"), str(demo / "good"), "--as-of", AS_OF, "--out", str(tmp_path)]) == 0
    assert "PUBLISH" in (tmp_path / "reports" / f"good-{AS_OF}.md").read_text(encoding="utf-8")
    assert not (tmp_path / "alerts").exists()


def test_the_bad_delivery_is_blocked_for_its_five_faults(demo, tmp_path, monkeypatch):
    monkeypatch.delenv("DQC_WEBHOOK_URL", raising=False)
    assert run.main([str(ROOT / "contracts"), str(demo / "bad"), "--as-of", AS_OF, "--out", str(tmp_path)]) == 1
    results = run.run(run.load_contracts(ROOT / "contracts"), demo / "bad", dt.date.fromisoformat(AS_OF))
    assert sorted((r.dataset, r.check) for r in results if r.blocks) == [
        ("distribution", "freshness week_start"), ("distribution", "range distribution_pct"),
        ("store_sales", "latest week_start complete"), ("store_sales", "sales value matches the feed's control total"),
        ("store_sales", "store_id in stores")]
    alert = (tmp_path / "alerts" / f"bad-{AS_OF}.md").read_text(encoding="utf-8")
    assert "BLOCKED" in alert and "nothing published" in alert


def test_the_alert_goes_to_the_webhook_only_when_one_is_set(demo, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(run, "post", lambda text, url: sent.append((url, text)))
    monkeypatch.setenv("DQC_WEBHOOK_URL", "https://example.com/hook")
    run.main([str(ROOT / "contracts"), str(demo / "bad"), "--as-of", AS_OF, "--out", str(tmp_path)])
    run.main([str(ROOT / "contracts"), str(demo / "good"), "--as-of", AS_OF, "--out", str(tmp_path)])
    assert [url for url, _ in sent] == ["https://example.com/hook"]
