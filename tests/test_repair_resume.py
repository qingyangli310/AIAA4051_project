import unittest
from src.repair.resume import repair_resume, resume_request
from src.executor.executor import execute_plan


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.grid = dict(environment_id='test', rows=6, cols=6,
                         start=[1, 0], goal=[4, 1], obstacles=[[4, 0]])
        self.candidate = ['down', 'down', 'down', 'right']
        self.feedback = dict(first_error_step=2, reason='obstacle_collision')

    def test_resume_and_stitch(self):
        def infer(prompt, limit):
            self.assertIn('Start: (3,0)', prompt)
            self.assertNotIn('Candidate path:', prompt)
            return 'Trace: (3,0) right (3,1) down (4,1)'
        out = repair_resume(infer, self.grid, self.candidate, self.feedback, 128)
        self.assertEqual(out['repaired_plan'], ['down','down','right','down'])
        self.assertTrue(execute_plan(self.grid, out['repaired_plan'])['success'])
        self.assertEqual(self.grid['start'], [1,0])

    def test_parse_failure_does_not_return_partial_prefix(self):
        out = repair_resume(lambda *_: 'Trace: (1,0) right (1,1)',
                            self.grid, self.candidate, self.feedback, 128)
        self.assertFalse(out['parse_success'])
        self.assertEqual(out['repaired_plan'], [])

    def test_bad_feedback_state_is_not_replaced_by_ground_truth(self):
        with self.assertRaises(ValueError):
            resume_request(self.grid, self.candidate,
                           dict(first_error_step=3, reason='obstacle_collision'))

    def test_already_at_goal_skips_model(self):
        grid = {**self.grid, 'goal': [3,0]}
        out = repair_resume(lambda *_: self.fail('must not infer'), grid,
                            self.candidate, self.feedback, 128)
        self.assertEqual(out['repaired_plan'], ['down','down'])

    def test_beams_reject_known_bad_first_action(self):
        class Infer:
            repair_num_beams = 2
            def repair_candidates(self, *_):
                return ['Trace: (3,0) down (4,0) right (4,1)',
                        'Trace: (3,0) right (3,1) down (4,1)']
        out = repair_resume(Infer(), self.grid, self.candidate, self.feedback, 128)
        self.assertTrue(execute_plan(self.grid, out['repaired_plan'])['success'])

    def test_exhausted_beams_do_not_return_known_collision(self):
        class Infer:
            repair_num_beams = 2
            def repair_candidates(self, *_):
                return ['Trace: (3,0) down (4,0) right (4,1)'] * 2
        out = repair_resume(Infer(), self.grid, self.candidate, self.feedback, 128)
        self.assertTrue(out['constraint_exhausted'])
        self.assertFalse(out['parse_success'])
        self.assertEqual(out['repaired_plan'], [])


if __name__ == '__main__':
    unittest.main()
