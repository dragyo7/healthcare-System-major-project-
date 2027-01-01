"""Two medicines of the same FDA class prescribed together are pointed out, never blocked (DEC-109)."""
import pytest

from cds_module.models import PrescriptionScreenRequest
from cds_module.orchestrator import CDSOrchestrator
from cds_module.test_medicine_pair_safety import NoRetrieval


@pytest.fixture(scope="module")
def cds():
    return CDSOrchestrator(rag_pipeline=NoRetrieval())


def screen(cds, new, active=()):
    return cds.screen_prescription(PrescriptionScreenRequest(candidate_medications=new, active_medications=list(active)))


@pytest.mark.parametrize("new,active,fda_class", [
    (["Tadalafil"], ["Sildenafil"], "Phosphodiesterase 5 Inhibitor"),
    (["Enalapril 5 mg"], ["Ramipril"], "Angiotensin Converting Enzyme Inhibitor"),
    (["Combiflam", "Diclofenac"], [], "Nonsteroidal Anti-inflammatory Drug"),  # through a combination tablet
])
def test_same_class_is_reported(cds, new, active, fda_class):
    r = screen(cds, new, active)
    found = [d for d in r.same_class if d.fda_class == fda_class]
    assert len(found) == 1 and set(found[0].involved_medications) == {*new, *active}
    assert r.screen_status != "no_alerts" and not r.contraindications


@pytest.mark.parametrize("new,active", [
    (["Metformin"], ["Glimepiride"]),
    (["Metformin"], ["Sildenafil", "Tadalafil"]),  # both already taken: not what is being prescribed
    (["Tadalafil"], ["Tadalafil 10 mg"]),  # the same ingredient has its own warning
    (["Augmentin"], []),
])
def test_nothing_to_report(cds, new, active):
    assert screen(cds, new, active).same_class == []


def test_a_medicine_without_a_class_is_named_as_not_compared(cds):
    assert any("Levetiracetam" in n for n in screen(cds, ["Levetiracetam"], ["Gabapentin"]).not_checked)
