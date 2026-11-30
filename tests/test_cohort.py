"""Each cohort filter removes exactly the records it should, on a tiny hand-made table."""
import numpy as np
import pandas as pd

from edgetriage.data import build_cohort


def _row(stay, subject, acuity=3.0, hr=80.0, rr=16.0, sbp=120.0, dbp=75.0, temp_f=98.6, spo2=98.0, cc="chest pain"):
    return dict(subject_id=subject, stay_id=stay, temperature=temp_f, heartrate=hr, resprate=rr, o2sat=spo2,
                sbp=sbp, dbp=dbp, pain="0", acuity=acuity, chiefcomplaint=cc)


def test_filters():
    triage = pd.DataFrame([
        _row(1, 10),                                  # kept
        _row(2, 10, hr=np.nan),                       # one vital missing: kept (imputed later)
        _row(3, 10, hr=np.nan, rr=np.nan),            # two missing: dropped
        _row(4, 10, acuity=np.nan),                   # no ESI level: dropped
        _row(5, 11),                                  # a child: dropped
        _row(6, 10, hr=400.0),                        # impossible pulse: dropped
        _row(7, 10, cc="___"),                        # redacted complaint: kept, category -1
    ])
    patients = pd.DataFrame({"subject_id": [10, 11], "anchor_age": [45, 12]})
    out = build_cohort(triage, patients, verbose=False)
    assert sorted(out["stay_id"]) == [1, 2, 7]
    assert abs(out.loc[out.stay_id == 1, "temperature_c"].iloc[0] - 37.0) < 1e-9
    assert out.loc[out.stay_id == 7, "chiefcomplaint_category"].iloc[0] == -1
    assert set(out["urgency_category"]) == {"Urgent"}
