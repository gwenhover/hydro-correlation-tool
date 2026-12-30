"""
Tests for the NWM retrospective fetch (fetchers.get_nwm_retrospective), which
reads the public NOAA S3 zarr. The store is replaced with a small in-memory
dataset, so these run offline.

    python -m unittest -v tethysapp.hydro_correlation_tool.tests.test_nwm_fetch
"""
import unittest
from unittest import mock

import numpy as np
import pandas as pd
import xarray as xr

from tethysapp.hydro_correlation_tool import fetchers


def _fake_store():
    time = pd.date_range('2018-01-01', periods=72, freq='h')
    flow = np.vstack([np.full(72, 2.0), np.arange(72, dtype='float64')]).T
    flow[48:, 0] = np.nan  # reach 101 has no data on the third day
    return xr.Dataset(
        {'streamflow': (('time', 'feature_id'), flow)},
        coords={'time': time, 'feature_id': [101, 202]},
    )


class NwmFetchTest(unittest.TestCase):

    def setUp(self):
        patcher = mock.patch.object(fetchers, '_get_nwm_ds', return_value=_fake_store())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_hourly_values_become_daily_means(self):
        data = fetchers.get_nwm_retrospective(202, '2018-01-01', '2018-01-03')
        self.assertEqual(data['dates'], ['2018-01-01', '2018-01-02', '2018-01-03'])
        self.assertEqual(data['values'], [11.5, 35.5, 59.5])
        self.assertEqual(data['units'], 'm^3/s')

    def test_days_without_data_are_dropped(self):
        data = fetchers.get_nwm_retrospective(101, '2018-01-01', '2018-01-03')
        self.assertEqual(data['dates'], ['2018-01-01', '2018-01-02'])
        self.assertEqual(data['values'], [2.0, 2.0])

    def test_date_range_is_respected(self):
        data = fetchers.get_nwm_retrospective(202, '2018-01-02', '2018-01-02')
        self.assertEqual(data['dates'], ['2018-01-02'])

    def test_unknown_reach_is_reported_as_invalid(self):
        data = fetchers.get_nwm_retrospective(999, '2018-01-01', '2018-01-03')
        self.assertEqual(data['dates'], [])
        self.assertEqual(data['error'], 'no data or invalid id')

    def test_reach_id_may_arrive_as_text(self):
        data = fetchers.get_nwm_retrospective('202', '2018-01-01', '2018-01-01')
        self.assertEqual(data['values'], [11.5])

    def test_store_failure_is_transient(self):
        with mock.patch.object(fetchers, '_get_nwm_ds', side_effect=OSError('S3 down')):
            data = fetchers.get_nwm_retrospective(202, '2018-01-01', '2018-01-03')
        self.assertEqual(data['error'], 'transient')


if __name__ == '__main__':
    unittest.main()
