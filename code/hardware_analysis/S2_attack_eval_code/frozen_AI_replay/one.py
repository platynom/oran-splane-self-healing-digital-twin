import sys, json
sys.path.insert(0,'.')
from run_rules import work
print(json.dumps(work(sys.argv[1])))
