"""Run an exact comparison without starting Streamlit: python -m clutchlab."""
import argparse
from dataclasses import replace
from pathlib import Path

from clutchlab.engine import exact_outcome, sensitivity, simulate
from clutchlab.reports import analysis_report
from clutchlab.scenarios import DEMO_SCENARIO, Scenario


def main(argv=None):
    parser=argparse.ArgumentParser(description="ClutchLab regulation-only basketball comparison; JSON output.")
    parser.add_argument("--scenario",type=Path,help="Saved scenario JSON; uses demo if omitted")
    parser.add_argument("--trials",type=int,help="Override simulation trials (1,000–200,000)")
    parser.add_argument("--seed",type=int,help="Override the random seed")
    parser.add_argument("--output",type=Path,help="Write report here instead of stdout")
    args=parser.parse_args(argv)
    try:
        scenario=Scenario.from_json(args.scenario.read_bytes()) if args.scenario else DEMO_SCENARIO
        overrides={k:getattr(args,k) for k in ("trials","seed") if getattr(args,k) is not None}
        scenario=replace(scenario,**overrides)
        exact=[exact_outcome(scenario.state,scenario.home,scenario.away,s,scenario.forced_three_pct if s==3 else None) for s in (2,3)]
        samples=[simulate(scenario.state,scenario.home,scenario.away,s,trials=scenario.trials,seed=scenario.seed,
                          forced_three_pct=scenario.forced_three_pct if s==3 else None) for s in (2,3)]
        report=analysis_report(scenario,*exact,*samples,sensitivity(scenario.state,scenario.home,scenario.away))
        if args.output:
            args.output.write_text(report,encoding="utf-8")
        else:
            print(report,end="")
    except (ValueError,OSError) as error:
        parser.error(str(error))


if __name__=="__main__":
    main()
