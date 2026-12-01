import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
from scenario_compare import resolve_scenario, compare_receivers, HISTORICAL_PRESETS
from allocation_checks import AllocationDataError

class ScenarioCompare(unittest.TestCase):
    def test_unknown_and_unsupported_fail_closed(self):
        for chosen in [['Missing'],['A']]:
            with self.assertRaises(AllocationDataError):
                resolve_scenario('case',chosen,['A','B'],[2,3],[[0,0],[0,0]],None)
    def test_receiver_and_zero_room_distinguished_from_closed(self):
        a={'closed':{0},'counts':[0,12,10], 'increases':[0,2,0]}
        b={'closed':{1},'counts':[12,0,10], 'increases':[10,0,0]}
        rows=compare_receivers(['A','B','C'],[2,10,10],[12,11,9],a,b)
        self.assertEqual([r['name'] for r in rows],['B','A'])
        self.assertEqual(rows[0]['a']['room'],-1)
        self.assertIsNone(rows[0]['b']['room'])
        self.assertEqual(rows[1]['b']['room'],0)
    def test_full_comparator_without_changing_sidebar(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'), default_timeout=30).run()
        self.assertFalse(app.exception)
        captions = [x.value for x in app.caption]
        self.assertIn('21 closures · 5,788 students redistributed · 31 open schools over capacity', captions)
        self.assertIn('17 closures · 4,607 students redistributed · 30 open schools over capacity', captions)
        self.assertTrue(any(x.startswith('56 of 56 receiving schools shown.') for x in captions))
        app.radio(key='compare_focus').set_value('Over capacity in either scenario').run()
        self.assertTrue(any(x.value.startswith('35 of 56 receiving schools shown.') for x in app.caption))
        app.radio(key='compare_focus').set_value('All receiving schools').run()
        self.assertEqual(app.metric[1].value,'73')
        app.selectbox(key='compare_a').set_value('No closures').run()
        app.selectbox(key='compare_b').set_value('Current sidebar selection').run()
        self.assertIn('No receiving schools match these selections.',[x.value for x in app.info])
        app.multiselect(key='manual_school').set_value(['Adams Elementary']).run()
        self.assertFalse(app.exception)
        self.assertIn('1 closure ·', ' '.join(x.value for x in app.caption))
