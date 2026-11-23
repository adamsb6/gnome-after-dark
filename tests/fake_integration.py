import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--state', type=Path, required=True)
parser.add_argument('action')
parser.add_argument('--seconds', type=int)
args = parser.parse_args()
state = json.loads(args.state.read_text()) if args.state.exists() else {'ok': True, 'enabled': False, 'timeout': 150}
if args.action in ['enable', 'disable']:
    state['enabled'] = args.action == 'enable'
elif args.action in ['lock-enable', 'lock-disable']:
    state['lockEnabled'] = args.action == 'lock-enable'
elif args.action == 'timeout':
    state['timeout'] = args.seconds
args.state.write_text(json.dumps(state))
print(json.dumps(state))
