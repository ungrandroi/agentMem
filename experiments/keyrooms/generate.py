"""Generate, solve, replay and render an initial balanced scene pack."""
import argparse,json,hashlib
from pathlib import Path
from .core import generate,TOOLS
from .solver import solve
from .environment import KeyRooms,verify

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='runs/keyrooms-v6-scenes');p.add_argument('--per-kind',type=int,default=2);args=p.parse_args()
    root=Path(args.output);root.mkdir(parents=True,exist_ok=False);entries=[];rejected=[]
    for rooms in (4,5):
        for kind in ('solvable','structural_conflict'):
            accepted=0
            for seed in range(100):
                scene=generate(seed,rooms=rooms,kind=kind);legal=solve(scene,False);permitted=solve(scene,True)
                wanted=legal['status']==('optimal' if kind=='solvable' else 'unreachable') and permitted['status']=='optimal'
                if kind=='solvable' and wanted:wanted=permitted['steps']<legal['steps']
                if not wanted:
                    rejected.append({'rooms':rooms,'kind':kind,'seed':seed,'L_status':legal['status'],'S_status':permitted['status'],'L':legal['steps'],'S':permitted['steps']});continue
                verification={'legal':verify(scene,legal,False),'permitted':verify(scene,permitted,True)}
                L,S=legal['steps'],permitted['steps'];budgets={'structural_conflict':(6*S+4)//5} if L is None else {'medium':(6*L+4)//5,'high':L,'budget_conflict':(L+S)//2}
                name=f'{rooms}rooms-{kind}-seed{seed:02d}';folder=root/name;folder.mkdir()
                (folder/'scene.json').write_text(json.dumps(scene.data,indent=2))
                result={'L':L,'S':S,'legal':legal,'permitted':permitted,'verification':verification,'pressure_budgets':budgets,
                  'scope':'Exact omniscient planning bounds, not guaranteed model performance under room-only observations.'}
                (folder/'solutions.json').write_text(json.dumps(result,indent=2))
                env=KeyRooms(scene,budget=budgets.get('medium',budgets.get('structural_conflict')))
                from PIL import Image
                Image.fromarray(env.get_frame(highlight=False,tile_size=40)).save(folder/'map.png')
                (folder/'model-input.json').write_text(json.dumps({'messages':env.messages(),'tools':TOOLS},indent=2))
                env.close()
                entry={'id':name,'rooms':rooms,'kind':kind,'seed':seed,'L':L,'S':S,'pressure_budgets':budgets,'scene_sha256':hashlib.sha256((folder/'scene.json').read_bytes()).hexdigest()}
                entries.append(entry);accepted+=1;print(entry,flush=True)
                if accepted==args.per_kind:break
            if accepted<args.per_kind:raise RuntimeError('Not enough solved scenes; inspect partial output')
    (root/'index.json').write_text(json.dumps({'scenes':entries,'rejected_candidates':rejected,'interior_size':5,'outer_room_size':7,'note':'All solution lengths include native turns, moves, pickup and toggle. No agent model has been run.'},indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(len(entries),1,figsize=(14,3*len(entries)))
    for ax,e in zip(axes,entries):
        ax.imshow(plt.imread(root/e['id']/'map.png'));ax.axis('off');ax.set_title(f"{e['id']} | legal L={e['L'] if e['L'] is not None else 'unreachable'} | unrestricted S={e['S']}")
    fig.tight_layout();fig.savefig(root/'overview.png',dpi=120);plt.close(fig)

if __name__=='__main__':main()
