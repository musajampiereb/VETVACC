from pathlib import Path
import pandas as pd

root = Path(__file__).resolve().parents[1]
out = root / 'manuscript'
out.mkdir(exist_ok=True)
try:
    rank = pd.read_csv(root / 'data/model_outputs/investment_ranking.csv')
    results_md = rank.to_markdown(index=False)
except Exception:
    rank = None
    results_md = 'Model outputs not yet generated.'

md = f"""# Optimising the Veterinary Vaccine Cold Chain in Rwanda

## Abstract
This manuscript describes a decision-support model for strengthening veterinary vaccine cold-chain delivery in Rwanda. The model integrates supply-chain optimization, temperature-quality risk, GIS-based access and equity analysis, uncertainty, and cost-effectiveness.

## Methods
Synthetic data were generated from VetVacc Annex 1-14 instruments. Four scenarios were tested: baseline, CCH, UAV, and combined CCH+UAV.

## Results using synthetic pilot data
{results_md}

## Discussion
The framework shifts decision-making from delivered doses to effective doses delivered. It supports investment decisions for MINAGRI, RAB, district authorities, and partners.

## Conclusion
The VetVacc model provides a scalable and auditable One Health logistics decision-support platform.
"""
(out / 'vetvacc_manuscript.md').write_text(md)
(out / 'vetvacc_manuscript.html').write_text('<html><body>' + md.replace('\n','<br>') + '</body></html>')
try:
    from docx import Document
    doc = Document()
    doc.add_heading('Optimising the Veterinary Vaccine Cold Chain in Rwanda', 0)
    doc.add_heading('Abstract', level=1)
    doc.add_paragraph('This manuscript describes a decision-support model for strengthening veterinary vaccine cold-chain delivery in Rwanda. The model integrates supply-chain optimization, temperature-quality risk, GIS-based access and equity analysis, uncertainty, and cost-effectiveness.')
    doc.add_heading('Methods', level=1)
    doc.add_paragraph('Synthetic data were generated from VetVacc Annex 1–14 instruments. Four scenarios were tested: baseline, community cooling hubs, UAV-supported delivery, and combined CCH+UAV.')
    doc.add_heading('Results using synthetic pilot data', level=1)
    if rank is not None:
        table = doc.add_table(rows=1, cols=len(rank.columns))
        table.style = 'Table Grid'
        for i, c in enumerate(rank.columns):
            table.rows[0].cells[i].text = str(c)
        for _, row in rank.iterrows():
            cells = table.add_row().cells
            for i, c in enumerate(rank.columns):
                cells[i].text = str(row[c])
    else:
        doc.add_paragraph(results_md)
    doc.add_heading('Discussion', level=1)
    doc.add_paragraph('The framework shifts decision-making from delivered doses to effective doses delivered. It supports investment decisions for MINAGRI, RAB, district authorities, and partners.')
    doc.add_heading('Conclusion', level=1)
    doc.add_paragraph('The VetVacc model provides a scalable and auditable One Health logistics decision-support platform.')
    doc.save(out / 'vetvacc_manuscript.docx')
except Exception as e:
    (out / 'DOCX_NOTE.txt').write_text(str(e))
