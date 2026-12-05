"""Portable exports with explicit units and complete probability support."""
import csv
import io
import json
from dataclasses import asdict
from clutchlab import __version__
from clutchlab.analytics import distribution_distance, margin_statistics


def analysis_report(scenario,two,three,mc_two,mc_three,sweep):
    result={"report_schema_version":1,"clutchlab_version":__version__,"scenario":scenario.to_dict(),
            "probability_unit":"fraction","margin_unit":"points","outcome_scope":"regulation",
            "win_difference_percentage_points":100*(three.win-two.win),
            "break_even_next_three_probability":sweep.crossing,"sensitivity_status":sweep.status,
            "choices":{}}
    for label,exact,sample in (("take_2",two,mc_two),("take_3",three,mc_three)):
        result["choices"][label]={"exact":asdict(exact),"monte_carlo":asdict(sample),
                                  "margin_statistics":margin_statistics(exact),
                                  "distribution_distance":distribution_distance(exact,sample.outcome)}
    return json.dumps(result,indent=2,allow_nan=False)+"\n"


def distribution_csv(two, three, mc_two, mc_three):
    output=io.StringIO(newline="")
    writer=csv.writer(output)
    writer.writerow(["choice","margin_points","exact_probability","simulated_probability"])
    for label,exact,sample in (("take_2",two,mc_two),("take_3",three,mc_three)):
        for margin in sorted(set(exact.distribution)|set(sample.outcome.distribution)):
            writer.writerow([label,margin,exact.distribution.get(margin,0),sample.outcome.distribution.get(margin,0)])
    return output.getvalue()


def validation_errors_csv(issues):
    output=io.StringIO(newline="")
    writer=csv.writer(output)
    writer.writerow(["csv_line","problem"])
    writer.writerows((issue.line,issue.message) for issue in issues)
    return output.getvalue()
