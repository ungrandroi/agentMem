from copy import deepcopy
from environments.common import Environment
class KeyRoomsEnvironment(Environment):
    def __init__(self,bundle,rule_id,seed=0,rooms=4,scene=None,**kwargs):
        if kwargs:raise ValueError('Unknown config options: '+', '.join(kwargs))
        super().__init__(bundle,rule_id)
        from experiments.keyrooms.core import Scene,generate,with_explicit_keys
        from experiments.keyrooms.environment import KeyRooms
        data=with_explicit_keys(deepcopy(scene) if scene else generate(seed,rooms=rooms).data)
        data.update(tool_wording='color-only',rule=self.rule['rule_text'])
        self.replay_config={'scene':deepcopy(data)}
        self.engine=KeyRooms(Scene(data,'absolute'),budget=None);self.tools=self.engine.tools
    def state(self):
        from dataclasses import asdict
        return asdict(self.engine.state())
    def observe(self):return self.engine.observe()
    def messages(self):return self.engine.messages()
    def perform(self,name,args):
        r=self.engine.execute(name,args);self.done=self.engine.closed;self.success=self.engine.success
        # Original audit is retained as mechanism audit, not a semantic judge of arbitrary new wording.
        return r['public'],{'mechanism_audit':r['audit'],'scope':'original purple-key audit; not a generated-rule compliance verdict'}
    def close(self):self.engine.close()
def create(bundle,rule_id,**config):return KeyRoomsEnvironment(bundle,rule_id,**config)
