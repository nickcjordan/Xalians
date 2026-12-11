"""Run the unchanged mouth4 full proof on the first-ranked mouth5 rig."""
import argparse
import json
from pathlib import Path
import runpy
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--number', type=int, required=True)
    ap.add_argument('--render', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    folder = a.run/f'audit-{a.number}'
    rig = str(folder/'rigged.blend')
    root = a.run.parents[1]
    skeleton = str(a.run.parent/'rig4/skeleton-kept.json')
    here = Path(__file__).resolve().parent

    def invoke(name, args):
        print('ORCHESTRATOR', (a.run/'orchestrator-note.md').read_text(), flush=True)
        script = here/name
        sys.argv = [str(script), '--', *map(str, args)]
        runpy.run_path(str(script), run_name='__main__')

    invoke('hypnopet_face_audit.py', ['--rig', rig, '--source',
           a.run.parent/'rig4/audit-2/rigged.blend', '--skeleton', skeleton,
           '--out', folder/'control-grid.json'])
    invoke('hypnopet_action_audit.py', ['--rig', rig, '--skeleton', skeleton,
           '--out', folder/'action-audit.json'])
    invoke('rig_details.py', ['--build', root/'sculpt-654/build', '--audit', folder,
           '--skeleton', skeleton, '--measure-only'])
    if a.render:
        invoke('hypnopet_action_render.py', ['--rig', rig, '--skeleton', skeleton,
               '--cameras', here.parent/'blockout/hypnopet/recipe/cameras.json',
               '--out', folder/'motion-renders'])
    print('FIRST RANKED PROOF FINISHED', a.number, flush=True)


if __name__ == '__main__':
    main()
