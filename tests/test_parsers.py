from amelimatch.parsing.ameli import parse_ameli_text
from amelimatch.parsing.vivinter import parse_vivinter_text

AMELI_SAMPLE = """
Décompte de remboursement - mars 2024
Assuré : MME DUPONT MARTINE

05/03/2024 PHARMACIE CENTRE VILLE       12,50   12,50   10,00
12/03/2024 CONSULTATION DR MARTIN 25,00 25,00 16,50
28/03/2024 OPTICIEN LUNETTERIE         142,00  142,00   84,20
"""

VIVINTER_SAMPLE = """
Décompte Vivinter - 2024/03
05/03/2024 PHARMACIE CENTRE VILLE       12,50   10,00    2,50
28/03/2024 OPTICIEN LUNETTERIE          142,00   84,20   20,00
15/03/2024 OSTEO PATRICIEN              55,00    0,00   30,00
"""


def test_parse_ameli_lines():
    items = parse_ameli_text(AMELI_SAMPLE, "2024-03", "decompte_ameli_2024-03.pdf")
    assert len(items) == 3
    pharma = items[0]
    assert pharma.care_date.isoformat() == "2024-03-05"
    assert pharma.amount_paid == 12.50
    assert pharma.base_amount == 12.50
    assert pharma.secu_paid == 10.00
    assert pharma.beneficiary.startswith("MME DUPONT")
    assert pharma.source == "ameli"
    opticien = items[2]
    assert opticien.label.upper().startswith("OPTICIEN")
    assert opticien.secu_paid == 84.20


def test_parse_vivinter_lines():
    items = parse_vivinter_text(VIVINTER_SAMPLE, "2024-03", "decompte_vivinter_2024-03.pdf")
    assert len(items) == 3
    pharma = items[0]
    assert pharma.care_date.isoformat() == "2024-03-05"
    assert pharma.amount_paid == 12.50
    assert pharma.secu_paid == 10.00
    assert pharma.compen_paid == 2.50
    osteo = items[2]
    assert osteo.compen_paid == 30.00
    assert osteo.source == "vivinter"


def test_empty_text_yields_no_items():
    assert parse_ameli_text("", "2024-03") == []
    assert parse_vivinter_text("aucune ligne utile\n", "2024-03") == []
