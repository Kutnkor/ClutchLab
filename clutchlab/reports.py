"""Portable exports with explicit units and complete probability support."""
import csv
import io


def distribution_csv(two, three, mc_two, mc_three):
    output=io.StringIO(newline="")
    writer=csv.writer(output)
    writer.writerow(["choice","margin_points","exact_probability","simulated_probability"])
    for label,exact,sample in (("take_2",two,mc_two),("take_3",three,mc_three)):
        for margin in sorted(set(exact.distribution)|set(sample.outcome.distribution)):
            writer.writerow([label,margin,exact.distribution.get(margin,0),sample.outcome.distribution.get(margin,0)])
    return output.getvalue()
