import unittest

from gardenwater.logic import Controller, Debouncer


def drive(ctl, steps):
    """steps: Liste (t, ac_in1, ac_in2, ac_in4) -> letzte Outputs."""
    out = None
    for t, a1, a2, a4 in steps:
        out = ctl.update(t, a1, a2, a4)
    return out


def hold(ctl, t0, t1, a1=False, a2=False, a4=False, dt=0.1):
    out = None
    for i in range(int(round((t1 - t0) / dt)) + 1):
        out = ctl.update(round(t0 + i * dt, 6), a1, a2, a4)
    return out


class DebounceTests(unittest.TestCase):
    def test_short_pulse_ignored(self):
        d = Debouncer(0.2)
        self.assertFalse(d.update(True, 0.0))
        self.assertFalse(d.update(True, 0.1))
        self.assertFalse(d.update(False, 0.15))
        self.assertFalse(d.update(False, 0.5))

    def test_stable_value_accepted(self):
        d = Debouncer(0.2)
        d.update(True, 0.0)
        self.assertTrue(d.update(True, 0.2))
        d.update(False, 1.0)
        self.assertTrue(d.update(False, 1.1))
        self.assertFalse(d.update(False, 1.3))


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.c = Controller(run_time=1800, long_press=1.0)

    def test_idle(self):
        o = self.c.update(0, False, False, False)
        self.assertEqual((o.pump, o.lamp), (False, False))

    def test_ac_in1_or_ac_in2_switch_both(self):
        for a1, a2 in ((True, False), (False, True), (True, True)):
            c = Controller()
            o = c.update(0, a1, a2, False)
            self.assertEqual((o.pump, o.lamp), (True, True))
        o = c.update(1, False, False, False)
        self.assertEqual((o.pump, o.lamp), (False, False))

    def test_short_ac_in4_does_nothing(self):
        hold(self.c, 0, 0.9, a4=True)
        o = self.c.update(1.0 - 0.05, False, False, False)
        self.assertFalse(o.lamp)

    def test_long_ac_in4_starts_timer(self):
        o = hold(self.c, 0, 1.0, a4=True)
        self.assertTrue(o.lamp and o.pump)
        o = hold(self.c, 1.1, 1000)
        self.assertTrue(o.lamp)
        o = self.c.update(1.0 + 1800 - 1, False, False, False)
        self.assertTrue(o.lamp)
        o = self.c.update(1.0 + 1800, False, False, False)
        self.assertFalse(o.lamp or o.pump)

    def test_ac_inputs_keep_running_after_timer(self):
        hold(self.c, 0, 1.0, a4=True)
        self.c.update(1.1, False, False, False)
        o = self.c.update(2000, True, False, False)
        self.assertTrue(o.lamp)
        o = self.c.update(2001, False, False, False)
        self.assertFalse(o.lamp)

    def test_second_long_press_cancels_when_ac_inactive(self):
        hold(self.c, 0, 1.0, a4=True)
        self.c.update(1.5, False, False, False)
        o = hold(self.c, 10, 11.0, a4=True)
        self.assertFalse(o.pump or o.lamp)
        self.assertEqual(self.c.timer_remaining(11.0), 0.0)

    def test_ac_in4_ignored_while_ac_in1_or_ac_in2_active(self):
        for a1, a2 in ((True, False), (False, True)):
            c = Controller()
            hold(c, 0, 1.0, a1=a1, a2=a2, a4=True)
            self.assertEqual(c.timer_remaining(1.0), 0.0)
            o = c.update(2, False, False, False)
            self.assertFalse(o.lamp)

    def test_ac_in4_ignored_does_not_fire_later_when_ac_drops(self):
        hold(self.c, 0, 1.0, a1=True, a4=True)
        hold(self.c, 1.1, 3.0, a4=True)  # AC_IN1 weg, AC_IN4 weiter gehalten
        self.assertEqual(self.c.timer_remaining(3.0), 0.0)

    def test_module_cancels_running_timer(self):
        hold(self.c, 0, 1.0, a4=True)
        self.assertGreater(self.c.timer_remaining(1.0), 0)
        o = self.c.update(10, True, False, False)
        self.assertTrue(o.pump and o.lamp)
        self.assertEqual(self.c.timer_remaining(10), 0.0)
        # Modul fertig: Pumpe aus, kein Timer-Rest mehr
        o = self.c.update(20, False, False, False)
        self.assertFalse(o.pump or o.lamp)

    def test_ac_in4_ignored_while_module_active_after_cancel(self):
        hold(self.c, 0, 1.0, a4=True)
        o = hold(self.c, 10, 11.0, a1=True, a4=True)
        self.assertTrue(o.lamp)
        self.assertEqual(self.c.timer_remaining(11.0), 0.0)

    def test_held_ac_in4_fires_only_once(self):
        hold(self.c, 0, 5.0, a4=True)
        self.assertGreater(self.c.timer_remaining(5.0), 0)


class ResetTests(unittest.TestCase):
    def test_reset_clears_timer(self):
        c = Controller()
        hold(c, 0, 1.0, a4=True)
        self.assertGreater(c.timer_remaining(1.0), 0)
        c.reset()
        self.assertEqual(c.timer_remaining(1.0), 0.0)
        self.assertFalse(c.update(2.0, False, False, False).lamp)


if __name__ == "__main__":
    unittest.main()
