"""Multi-closure allocation invariants against an independent direct oracle."""
import ast
import itertools
import random
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest
from allocation_checks import AllocationDataError, validate_destinations, validate_totals, apportion_whole_students
ROOT = Path(__file__).resolve().parents[1]

class MultiClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=pd.read_csv(ROOT/'data/performance_data_2023.csv')
        cls.names=cls.data.School.tolist()
        cls.counts=cls.data['Total AAFTE* Enrollment (ENROLLMENT)'].to_numpy()
        cls.weights=pd.read_csv(ROOT/'data/redistribution_matrix.csv',index_col=0).to_numpy()
        fn=next(n for n in ast.parse((ROOT/'app.py').read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='reallocate_student_counts')
        ns={'np':np,'AllocationDataError':AllocationDataError}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),'app.py','exec'),ns)
        cls.allocate=staticmethod(ns['reallocate_student_counts'])

    def assert_scenario(self, closed, counts=None, weights=None, names=None):
        counts=self.counts if counts is None else np.asarray(counts)
        weights=self.weights if weights is None else np.asarray(weights)
        names=self.names if names is None else names
        closed=list(closed); opened=[i for i in range(len(counts)) if i not in closed]
        unsupported=[i for i in closed if counts[i]>0 and not any(weights[i,j]>0 for j in opened)]
        if unsupported:
            with self.assertRaises(AllocationDataError): validate_destinations(counts,weights,closed,names)
            with self.assertRaises(AllocationDataError): self.allocate(counts,weights,closed)
            return False
        validate_destinations(counts,weights,closed,names)
        actual=self.allocate(counts,weights,closed)
        expected=np.array(counts,dtype=float)
        expected[closed]=0
        # Independent one-pass oracle: sum each closed school's original enrollment
        # into its supported open destinations, renormalizing only those weights.
        for dest in opened:
            expected[dest] += sum(counts[src]*weights[src,dest]/sum(weights[src,j] for j in opened)
                                  for src in closed if counts[src]>0)
        np.testing.assert_allclose(actual,expected,rtol=0,atol=1e-7)
        displayed=np.array(apportion_whole_students(counts,actual,closed,names))
        validate_totals(counts,actual,displayed,closed)
        self.assertEqual(sum(displayed),sum(counts))
        self.assertTrue(np.all(actual[closed]==0)); self.assertTrue(np.all(displayed[closed]==0))
        self.assertTrue(np.all(displayed[opened]>=counts[opened]))
        for j in opened:
            if not any(weights[i,j]>0 for i in closed): self.assertEqual(displayed[j],counts[j])
        np.testing.assert_allclose(actual,self.allocate(counts,weights,list(reversed(closed))),rtol=0,atol=1e-7)
        return True

    def test_all_real_pairs(self):
        valid=blocked=0
        for closed in itertools.combinations(range(len(self.names)),2):
            with self.subTest(closed=[self.names[i] for i in closed]):
                if self.assert_scenario(closed): valid+=1
                else: blocked+=1
        print(f'Multi-closure pairs: {valid} conserved, {blocked} unsupported blocked')
        self.assertEqual(valid+blocked,2628)

    def test_seeded_larger_scenarios(self):
        rng=random.Random(20261118)
        valid=blocked=0
        for size in [3,5,10,20,35,36,50,60,70,72,73]:
            for _ in range(12):
                closed=rng.sample(range(73),size)
                with self.subTest(size=size,closed=closed):
                    if self.assert_scenario(closed): valid+=1
                    else: blocked+=1
        print(f'Larger multi-closures: {valid} conserved, {blocked} unsupported blocked')

    def test_mutual_closed_destinations_and_missing_routes(self):
        self.assertTrue(self.assert_scenario([0,1],[10,20,30,40],[[0,8,1,1],[8,0,1,3],[0,0,0,0],[0,0,0,0]],['A','B','C','D']))
        self.assertFalse(self.assert_scenario([0,1],[10,20,30],[[0,1,0],[1,0,0],[0,0,0]],['A','B','C']))
        # A->B->C is intentionally NOT inferred: A has no direct open destination.
        self.assertFalse(self.assert_scenario([0,1],[10,20,30],[[0,1,0],[0,0,1],[0,0,0]],['A','B','C']))
        self.assertTrue(self.assert_scenario([0,1],[0,20,30],[[0,0,0],[0,0,1],[0,0,0]],['A','B','C']))

    def test_real_exhausted_destination_selection_and_recovery(self):
        adams=self.names.index('Adams Elementary')
        closed=sorted(set([adams]+list(np.flatnonzero(self.weights[adams]>0))))
        self.assertFalse(self.assert_scenario(closed))
        app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
        app.multiselect(key='manual_school').set_value([self.names[i] for i in closed]).run()
        self.assertFalse(app.exception); self.assertTrue(app.error)
        self.assertIn('Adams Elementary',app.error[0].value)
        self.assertFalse(app.metric); self.assertFalse(app.dataframe)
        app.multiselect(key='manual_school').set_value(['Adams Elementary','Alki Elementary']).run()
        self.assertFalse(app.exception); self.assertFalse(app.error)
        self.assertEqual(app.metric[1].value,'71')

    def test_preset_full_table_conservation(self):
        app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
        app.checkbox[0].check().run()
        for key in ['example_1','example_2','example_3','example_4','example_a','example_b']:
            with self.subTest(preset=key):
                app.button(key=key).click().run()
                self.assertFalse(app.exception)
                if key=='example_3':
                    self.assertTrue(app.error); self.assertFalse(app.metric); self.assertFalse(app.dataframe)
                    continue
                self.assertFalse(app.error)
                frame=app.dataframe[-1].value
                self.assertEqual(frame['Total Enrollment'].sum(),24349)
                closed_names=set(app.dataframe[0].value.School)
                closed=[i for i,n in enumerate(self.names) if n in closed_names]
                self.assertTrue(self.assert_scenario(closed))
                self.assertTrue((frame.loc[frame.School.isin(closed_names),'Total Enrollment']==0).all())
                self.assertEqual(int(app.metric[1].value),73-len(closed))

if __name__=='__main__': unittest.main()
