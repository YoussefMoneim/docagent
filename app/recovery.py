"""Small supervised 1-nearest-neighbour baseline. Scores measure similarity, not probabilities."""

from math import sqrt

EXAMPLES = {
    "number": ["invoice number", "invoice reference", "رقم المستند", "مرجع الفاتورة"],
    "supplier": ["vendor", "supplier name", "اسم المورد", "اسم البائع"],
    "date": ["issue date", "invoice date", "تاريخ الفاتورة", "تاريخ الإصدار"],
    "subtotal": [
        "net amount",
        "before tax",
        "المبلغ قبل الضريبة",
        "المجموع قبل الضريبة",
    ],
    "vat": ["vat amount", "value added tax", "ضريبة القيمة المضافة", "قيمة الضريبة"],
    "total": ["grand total", "amount due", "الإجمالي المستحق", "المبلغ الإجمالي"],
}


def features(label):
    text = " " + label.strip().lower() + " "
    return {text[i : i + n] for n in (2, 3) for i in range(len(text) - n + 1)}


TRAINING = [
    (field, features(label)) for field, labels in EXAMPLES.items() for label in labels
]


def predict(label):
    query = features(label)
    scores = {}
    for key, example in TRAINING:
        similarity = len(query & example) / sqrt(len(query) * len(example))
        scores[key] = max(scores.get(key, 0), similarity)
    first, second, *_ = sorted(scores, key=lambda key: scores[key], reverse=True)
    if scores[first] >= 0.65 and scores[first] - scores[second] >= 0.12:
        return first
    return None
