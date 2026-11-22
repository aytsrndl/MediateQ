import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

import run_all_questions as runner
from src.role_router import create_agents_for_domain, get_roles_for_domain
from src.schemas import Domain, LiteracyLevel, QuestionInput, Vote
from src.topologies.factory import create_topology


class RecordingLLM:
    model = "offline-test"

    def __init__(self):
        self.calls = []

    def generate_structured(self, prompt, output_schema):
        self.calls.append(prompt)
        if output_schema is Vote:
            return Vote(agent_name="test", selected_candidate_id="A", brief_reason="test")
        return output_schema(
            agent_name="test",
            revised_question=f"Revision {len(self.calls)}?",
            meaning_preserved=True,
            unsupported_information_added=False,
            brief_note="Offline test",
        )


class RoleFreeTests(unittest.TestCase):
    def test_all_domains_and_topologies_preserve_call_structure_without_specialist_roles(self):
        for domain in Domain:
            for name in ("independent", "centralized", "decentralized", "hybrid", "fully_connected"):
                with self.subTest(domain=domain, topology=name):
                    question = QuestionInput(
                        question_id=1, text="When should I seek help?", domain=domain,
                        literacy_level=LiteracyLevel.VERY_LOW,
                    )
                    clinical_llm, generic_llm = RecordingLLM(), RecordingLLM()
                    clinical = create_agents_for_domain(domain, clinical_llm)
                    generic = create_agents_for_domain(domain, generic_llm, role_free=True)
                    self.assertEqual(len(clinical), len(generic))
                    self.assertEqual(list(get_roles_for_domain(domain)), [a.name for a in clinical])
                    self.assertEqual(len({a.role_description for a in generic}), 1)
                    self.assertEqual(len({a.name for a in generic}), len(generic))
                    clinical_result = create_topology(name, clinical).run(question)
                    topology = create_topology(name, generic)
                    first, second, votes, final = topology.run(question)
                    self.assertEqual(len(clinical_llm.calls), len(generic_llm.calls))
                    self.assertEqual(len(generic_llm.calls), len(first) + len(second) + len(votes) + topology.extra_llm_calls)
                    self.assertEqual(final.decision_method, clinical_result[3].decision_method)
                    # Proposal task/rules are identical; only the ROLE block changes.
                    self.assertEqual(clinical_llm.calls[0].split("\nTASK:", 1)[1], generic_llm.calls[0].split("\nTASK:", 1)[1])
                    for prompt in generic_llm.calls:
                        self.assertIn(question.text, prompt)
                        self.assertIn(domain.value, prompt)
                        for role, description in get_roles_for_domain(domain).items():
                            self.assertNotIn(role, prompt)
                            self.assertNotIn(description, prompt)

    def test_runner_writes_distinct_condition_and_keeps_existing_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            llm = RecordingLLM()
            with patch.object(runner, "RESULTS_DIR", Path(directory)), patch.object(runner, "create_llm_client", return_value=llm), contextlib.redirect_stdout(io.StringIO()):
                completed = runner.run_pipeline(
                    LiteracyLevel.VERY_LOW, "independent", question_ids=[1, 11, 21], role_free=True
                )
            self.assertTrue(completed)
            files = list(Path(directory).glob("*independent_role_free*.xlsx"))
            self.assertEqual(len(files), 1)
            workbook = load_workbook(files[0])
            sheet = workbook["Final Results"]
            self.assertEqual(sheet.max_row, 4)
            self.assertEqual(sheet.cell(1, 19).value, "LLM Calls")
            self.assertEqual(sheet.cell(1, 20).value, "Agent Mode")
            self.assertEqual(sheet.cell(1, 21).value, "Agent Count")
            for row in sheet.iter_rows(min_row=2, values_only=True):
                self.assertEqual(row[3], "independent")
                self.assertIn("independent_role_free", row[8])
                self.assertEqual(row[19], "role_free")
                expected = 4 if row[0] == 21 else 3
                self.assertEqual(row[20], expected)
                self.assertEqual(row[18], expected + 1)
                self.assertEqual(len(json.loads(row[15])), expected)
                self.assertIn("Rewriter 1", row[13])
            workbook.close()

    def test_cli_reports_incomplete_run_as_failure(self):
        with patch("sys.argv", ["run_all_questions.py", "--role-free", "--topology", "independent"]), patch.object(runner, "run_pipeline", return_value=False):
            with self.assertRaises(SystemExit) as error:
                runner.main()
            self.assertEqual(error.exception.code, 1)

    def test_runner_reports_provider_failure_without_claiming_completion(self):
        class BrokenLLM(RecordingLLM):
            def generate_structured(self, prompt, output_schema):
                raise RuntimeError("Simulated provider failure")

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runner, "RESULTS_DIR", Path(directory)), patch.object(runner, "create_llm_client", return_value=BrokenLLM()), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertFalse(runner.run_pipeline(LiteracyLevel.VERY_LOW, "independent", limit=1, role_free=True))
            self.assertEqual(list(Path(directory).glob("*.xlsx")), [])


if __name__ == "__main__":
    unittest.main()
