"""Run inside the chosen Conda env; normalize local build URLs to version pins."""
from importlib.metadata import distributions
from pathlib import Path

pins = {}
for dist in distributions():
    name = dist.metadata['Name']
    if name.lower().replace('_', '-') not in {'coverage-adaptive-testgen', 'pip', 'setuptools', 'wheel'}:
        pins[name.lower()] = f'{name}=={dist.version}'
Path('env-locks/linux-64.pip.txt').write_text('\n'.join(pins[k] for k in sorted(pins)) + '\n')
