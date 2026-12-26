"""Pass a small, original one-page PDF through the production Poppler path."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from engine import Encoder, Library


def sample_pdf():
    stream = b'BT /F1 12 Tf 30 700 Td (Juniper trees shade the riverside path.) Tj ET'
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
        b'/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length %d >>\nstream\n%s\nendstream' % (len(stream), stream),
    ]
    data = b'%PDF-1.4\n'
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += b'%d 0 obj\n%s\nendobj\n' % (i, obj)
    xref = len(data)
    data += b'xref\n0 6\n0000000000 65535 f \n'
    for pos in offsets:
        data += b'%010d 00000 n \n' % pos
    return data + b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n' % xref + b'%%EOF\n'


class PDF(unittest.TestCase):
    def test_pdf_search_and_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Survey.pdf'
            path.write_bytes(sample_pdf())
            (Path(folder) / 'Damaged.pdf').write_bytes(b'not a PDF')
            lib = Library(folder, Encoder())
            self.assertEqual(lib.refresh(), 1)
            self.assertEqual(lib.skipped, ['Damaged.pdf'])
            self.assertEqual(lib.search('riverside')[0]['name'], path.name)
            self.assertEqual(lib.summary(path.name), ['Juniper trees shade the riverside path.'])
