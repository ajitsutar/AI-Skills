"""Read a workbench operation's registered Python implementation without importing optional dependencies."""
import argparse
import ast
import hashlib
import json
from pathlib import Path


def source_for(operation, scripts=None):
    scripts = Path(scripts or Path(__file__).resolve().parent)
    entry = scripts/'quant_workbench.py'
    tree = ast.parse(entry.read_bytes())
    mappings = {'OPERATIONS'}
    for stmt in tree.body:
        expr = stmt.value if isinstance(stmt,ast.Expr) else None
        if (isinstance(expr,ast.Call) and isinstance(expr.func,ast.Attribute) and expr.func.attr=='update'
                and isinstance(expr.func.value,ast.Name) and expr.func.value.id=='OPERATIONS'
                and len(expr.args)==1 and isinstance(expr.args[0],ast.Name)):
            mappings.add(expr.args[0].id)
    binding = None
    for stmt in tree.body:
        if (not isinstance(stmt,ast.Assign) or not isinstance(stmt.value,ast.Dict)
                or not any(isinstance(t,ast.Name) and t.id in mappings for t in stmt.targets)):
            continue
        for key, value in zip(stmt.value.keys,stmt.value.values):
            if isinstance(key,ast.Constant) and key.value == operation:
                if isinstance(value,ast.Attribute) and isinstance(value.value,ast.Name):
                    binding = (value.value.id+'.py',value.attr,key.lineno)
                elif isinstance(value,ast.Name):
                    binding = (entry.name,value.id,key.lineno)
    if not binding:
        raise ValueError('No direct static registration recovered; inspect the registry expansion or use the loaded catalog')
    filename, function, line = binding
    raw=(scripts/filename).read_bytes()
    text=raw.decode('utf-8-sig')
    definitions=[n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==function]
    if len(definitions)!=1:
        raise ValueError('Registered symbol requires further import or wrapper tracing')
    node=definitions[0]
    return {'operation':operation,'dispatcher':entry.name,'registration_line':line,
            'module':filename,'function':function,'line_start':node.lineno,'line_end':node.end_lineno,
            'source_sha256':hashlib.sha256(raw).hexdigest(),'source':ast.get_source_segment(text,node),
            'runtime_execution_observed':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation')
    print(json.dumps(source_for(parser.parse_args().operation),indent=2))
