import os, sys
rel = 'data/sample_pdfs/sample_statement.pdf'
abs_path = os.path.abspath(rel)
print('REL_EXISTS', os.path.exists(rel))
print('ABS', abs_path)
print('ABS_EXISTS', os.path.exists(abs_path))
