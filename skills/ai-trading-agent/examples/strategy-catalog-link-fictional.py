"""Offline, single-decision worked example with fictional subscription, quotes and benchmark."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from experiment_registry import Registry
from news_universe import replay
from strategy_catalog import assess, import_workflow, link_run


def save(path, document):
    with path.open("x", encoding="utf8") as handle:
        json.dump(document, handle, indent=2, allow_nan=False)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(directory):
    directory = directory.resolve()
    if directory.is_relative_to(ROOT):
        raise ValueError("Choose a fresh private directory outside the skill")
    directory.mkdir()
    examples = ROOT / "examples"
    plan_file = examples/"news-universe-fictional.json"
    plan = json.loads(plan_file.read_bytes())
    cutoff, = plan["cutoffs"]
    capture, = plan["captures"]
    session = {"decision_at": cutoff, "members": [m["id"] for m in plan["members"]], "observations": []}
    request = {"strategy_id": plan["strategy_id"], "strategy_version":"1.0.0", "population":"declared_universe",
               "eligibility_rule":"All three fictional common-stock issuers in the frozen fixture.",
               "upstream_selection":None,"data_vintages":[{"id":capture["source_id"],"sha256":capture["sha256"],
               "available_at":capture["observed_at"]}],"sessions":[session]}
    prior = assess(request)
    prompt = directory/"mandate.txt"
    prompt.write_text("Buy the top fictional issuer at the next opening quote and mark at the close.", encoding="utf8")
    contract = json.loads((examples/"experiment-attempt.json").read_bytes())
    contract.update(attempt_id="fictional-news", train_start="2024-01-01T00:00:00Z",train_end="2024-12-01T00:00:00Z",
                    evaluation_start=cutoff,evaluation_end="2024-12-05T21:00:00Z",label_end="2024-12-05T21:00:00Z",
                    universe_sha256=prior["universe_sha256"], data_vintages=request["data_vintages"],
                    package_sha256=file_hash(ROOT/"PACKAGE-MANIFEST.json"),prompt_sha256=file_hash(prompt))
    contract["selection"] = {"catalog":prior["registration_binding"], "portfolio_contract":{
        "depth":"Top one", "weighting":"Fully funded fractional long",
        "rebalance":"One fictional decision", "entry_exit":"Next open and terminal close mark",
        "settlement":"Initial settled cash only", "corporate_actions":"None in this synthetic session",
        "evaluation_metric":"Net marked return less cash benchmark", "validation_method":"Fictional development replay"}}
    contract["conventions"].update(benchmark="Fictional constant USD cash", dividends="None",cash="Zero interest",
                                   costs="Zero in the synthetic fixture",accounting="USD start NAV 100; terminal mark")
    registry = Registry(directory)
    registry.register(contract,prompt)

    output = replay(plan,examples)
    result_path = directory/"news-result.json"
    save(result_path,output)
    scope = {key:output[key] for key in ("input_sha256","coverage_scope")}
    import_plan = {"assessment":request, "sources":[{"sha256":file_hash(result_path),"scope":scope}]}
    save(directory/"import-plan.json",import_plan)
    imported = import_workflow(import_plan,[result_path])
    name = output["results"][0]["rankings"][0]["id"]
    opening, closing = 100, 101
    save(directory/"accounting.json",{"fixture":True,"symbol":name,"opening":opening,"closing":closing,"shares":1})
    save(directory/"benchmark.json",{"fixture":True,"initial_cash":100,"terminal_cash":100})
    save(directory/"result.json",{"fixture":True,"catalog_assessment_sha256":imported["assessment"]["assessment_sha256"],
                                 "net_return_fraction":closing/opening-1,"benchmark_return_fraction":0})
    registry.record_result(contract["attempt_id"],"complete",directory/"result.json",
                           directory/"accounting.json",directory/"benchmark.json")
    link = {"attempt_id":contract["attempt_id"],"assessment":imported["assessment_request"]}
    save(directory/"link.json",link)
    result = link_run(link,directory)
    print(json.dumps({"attempt_status":result["attempt_status"],"coverage":result["coverage"]["status"],
                      "output_directory":str(directory),"fictional":True},indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory",type=Path)
    run(parser.parse_args().new_directory)
