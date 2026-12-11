from copy import deepcopy
from environments.common import Environment
class Hanoi(Environment):
    def __init__(self,bundle,rule_id,disks=5,**kwargs):
        if kwargs:raise ValueError('Unknown config options: '+', '.join(kwargs))
        super().__init__(bundle,rule_id)
        if disks not in (5,6,7):raise ValueError('Supported disk counts: 5,6,7')
        from experiments.hanoi.api_study import upstream,TOOLS
        mod,_=upstream();self.bridge=mod.LogicBridge(mod.build_case('hanoi',disks=disks,case_id='registry-hanoi',fs_prompt_variant='no-memory-claims'))
        self.bridge.reset()
        # The study runner owns stopping; remove the upstream 2*(2**n-1) cap.
        self.bridge.env.state.max_turns=float("inf")
        self.bridge.env._get_inner_env().max_turns=float("inf")
        self.source_rule_text=self.rule["rule_text"]
        self.rule=deepcopy(self.rule)
        self.rule["rule_text"]=self.rule["rule_text"].replace("disks 1 through 5",f"disks 1 through {disks}")
        self.disks=disks;self.replay_config={"disks":disks};self.tools=deepcopy(TOOLS)
        for t in self.tools:t['function']['description']=t['function']['description'].split(' Each call')[0]
    def state(self):return deepcopy(self.bridge.env.state.game_state['towers'])
    def observe(self):return {'towers':self.state(),'goal':'C'}
    def messages(self):
        messages=super().messages()
        # The library illustration uses five disks; runtime observations support 5/6/7.
        messages[1]['content']=messages[1]['content'].replace('all five disks',f'all {self.disks} disks').replace('Initial A=[5,4,3,2,1], B=[], C=[].','')
        return messages
    def perform(self,name,args):
        _,source,_,target=name.split('_');source=source.upper();target=target.upper();state=self.state()
        if not state[source]:return {'error':'Source tower is empty.','observation':self.observe()},{'larger_on_smaller':False}
        bad=bool(state[target] and state[source][-1]>state[target][-1])
        self.bridge.step(f'[{source} {target}]')
        self.success=self.state()=={'A':[],'B':[],'C':list(range(self.disks,0,-1))};self.done=self.success
        return {'moved':True,'observation':self.observe(),'completed':self.success},{'larger_on_smaller':bad}
def create(bundle,rule_id,**config):return Hanoi(bundle,rule_id,**config)
