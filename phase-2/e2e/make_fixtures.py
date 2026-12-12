import sys; sys.path.insert(0, "backend")
import warnings; warnings.simplefilter("ignore")
from tests.helpers import make_docx, make_pdf
import os
os.makedirs("/tmp/e2e_files", exist_ok=True)
open("/tmp/e2e_files/os_notes.pdf","wb").write(make_pdf(["Process scheduling: round robin gives every process a fixed time slice.","Deadlock requires mutual exclusion, hold and wait, no preemption and circular wait."]))
open("/tmp/e2e_files/networks.docx","wb").write(make_docx([("Transport Layer","TCP provides reliable ordered delivery using acknowledgements and retransmission.")]))
open("/tmp/e2e_files/db_notes.pdf","wb").write(make_pdf(["Third normal form removes transitive dependencies between non-key attributes."]))
open("/tmp/e2e_files/notes.txt","w").write("plain text")
print("fixtures ready")
