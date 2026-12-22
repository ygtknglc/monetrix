from app.categorize.llm import LLMError
from scripts.evaluate_invoices import load_cases, score


class Fake:
    def __init__(self, answer):
        self.answer, self.texts = answer, []

    def read_invoice(self, text):
        self.texts.append(text)
        return self.answer(len(self.texts) - 1)


def test_a_perfect_reader_scores_every_field_and_sees_masked_text():
    cases = load_cases()
    fake = Fake(lambda n: cases[n]["expected"])
    correct, results = score(fake, cases)
    assert (len(cases), correct) == (5, 20)
    assert all(not r["wrong"] for r in results)
    assert "TR33" not in fake.texts[1] and "8.400,00" in fake.texts[1]


def test_wrong_fields_and_failures_are_counted():
    cases = load_cases()

    def answer(n):
        if n == 0:
            raise LLMError("Model request failed")
        if n == 1:
            return None
        return {**cases[n]["expected"], "amount": "1.00"}

    correct, results = score(Fake(answer), cases)
    assert correct == 9
    assert results[0]["error"] and results[2]["wrong"] == ["amount"]
