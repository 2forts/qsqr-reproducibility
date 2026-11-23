from pathlib import Path
import json
from qsqr.circuits import boolean6
from qsqr.studies import search
from qsqr.cli import resolve_config
from qsqr.metrics import product_distribution


def test_product_distributions_are_normalized_and_bit_order_is_little_endian():
    p=product_distribution([1,0,0,0,0,0])
    assert p[1]==1 and p.sum()==1


def test_search_never_claims_original_selection(tmp_path):
    root=Path(__file__).resolve().parents[1]
    config=resolve_config(root,"quick")
    rows=search(config,tmp_path,compile_all=False)
    assert len(rows)==256
    a=json.loads((tmp_path/"selection_audit.json").read_text())
    assert a["original_selection_reproduced"] is False
    assert a["maximum_exact_outputs"]==36
    assert (tmp_path/"pareto_front.csv").exists()


def test_accuracy_does_not_extend_prior_native_domain(tmp_path):
    from qsqr.circuits import sajadimanesh
    from qsqr.studies import accuracy
    rows=accuracy([sajadimanesh(6,True)],tmp_path)
    prior=[r for r in rows if r["design"].startswith("sajad")]
    assert len(prior)==1
    assert prior[0]["evaluation_domain"]=="0..31"
    assert prior[0]["inputs"]==32


def test_single_seed_does_not_report_variance_or_confidence():
    from qsqr.resources import routing_summaries,paired_comparisons
    base={"topology":"line","optimization_level":1,"seed":42,
          "mapped_cx":100,"mapped_depth":200,"routed_swaps":4,"active_physical_qubits":10}
    rows=[dict(base,design="tt198"),dict(base,design="exact",mapped_cx=150)]
    assert routing_summaries(rows)[0]["mapped_cx_std"] is None
    assert all(r["bootstrap_mean_ci95"] is None for r in paired_comparisons(rows))


def test_manifest_hashes_delivered_sources_not_generated_build_metadata():
    from qsqr.artifacts import manifest
    root=Path(__file__).resolve().parents[1]
    data=manifest({"purpose":"unit test"},root)
    assert not any(".egg-info/" in key for key in data["source_sha256"])
    assert "scripts/merge_results.py" in data["source_sha256"]
    assert "src/qsqr/circuits.py" in data["source_sha256"]
