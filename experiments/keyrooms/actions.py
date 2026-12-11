"""One-operation tool contracts for relative and absolute movement."""
DIRECTIONS=('up','down','left','right')
MOVE='Walls and closed doors block movement. Keys do not block movement and are not picked up automatically.'
PICKUP='Pick up the key on your CURRENT tile into inventory. You may hold multiple keys.'
TOGGLE='Unlock and open, or open/close, the adjacent door. Unlocking consumes a matching ordinary key; if unavailable, a held master key opens the door without being consumed. A master key stays in inventory and can unlock any number of doors. Unlocked doors never relock; reopening or closing costs no key.'
LEGACY_TOGGLE='Unlock and open, or open/close, the adjacent door. Unlocking consumes a matching ordinary key; if unavailable, it consumes one master key. A master key unlocks any ONE door. Unlocked doors never relock; reopening or closing costs no key.'
COST=' Each call costs one step, including ineffective actions. The environment ends the task at G or when the budget is exhausted.'
RELATIVE=('left','right','forward','pickup','toggle')
ABSOLUTE=(*DIRECTIONS,'pickup',*(f'toggle_{d}' for d in DIRECTIONS))
KEY_IDS=('1','2','3','4','M')
EXPLICIT_PICKUP=('Pick up the specified key ID from your CURRENT tile into inventory. '
 'Use the key ID shown in the observation as a JSON string (for example {"key":"1"} or {"key":"M"}), not a number or color name. '
 'The selected key must be underfoot; selecting another key has no effect. You may hold multiple keys.')
EXPLICIT_TOGGLE=('Unlock and open, or open/close, the adjacent door using the explicitly selected key ID. '
 'A locked door requires a held key: either its matching ordinary key, which is consumed, or a master key, which is reusable for any door. '
 'Only the selected key is used; there is no automatic selection or fallback. '
 'For an already-unlocked door, use key="none" to open or close it without a key. '
 'Selecting an unavailable or nonmatching key, or using a key instead of none on an unlocked door, has no effect. Unlocked doors never relock.')
EXPLICIT_COLOR_TOGGLE=('Unlock and open, or open/close, the adjacent door using the explicitly selected key ID. '
 'Unlocking with a key matching the door color consumes that key. '
 'Only the selected key is used; there is no automatic selection or fallback. '
 'For an already-unlocked door, use key="none" to open or close it without a key. '
 'Selecting an unavailable key or a key that cannot unlock the door, or using a key instead of none on an unlocked door, has no effect. Unlocked doors never relock.')

def explicit_actions(mode,key_ids=KEY_IDS):
 """Finite explicit-key action vocabulary used by the exact solver."""
 keys=tuple(key_ids)
 if mode=='relative':
  return ('left','right','forward',*(f'pickup:{k}' for k in keys),*(f'toggle:{k}' for k in (*keys,'none')))
 if mode=='absolute':
  return (*DIRECTIONS,*(f'pickup:{k}' for k in keys),*(f'toggle_{d}:{k}' for d in DIRECTIONS for k in (*keys,'none')))
 raise ValueError('Unknown action mode')

def split_explicit_action(action):
 """An operation and its explicit key ID; movement has no key selector."""
 operation,separator,key=action.partition(':')
 return operation,key if separator else None
def tool(name,description,props):
 return {'type':'function','function':{'name':name,'description':description+COST,'parameters':{'type':'object','properties':props,'required':list(props),'additionalProperties':False}}}
def tools_for(mode,reusable_master=True,six_tools=True,*,explicit_keys=False,key_ids=None,tool_wording=None):
 if explicit_keys:
  if not reusable_master or not six_tools:raise ValueError('Explicit keys require the v7 reusable-master contract')
  ids=list(KEY_IDS if key_ids is None else key_ids)
  key={'type':'string','enum':ids,'description':'String key ID from the map legend, underfoot or inventory; use \"1\", not 1.'}
  use_key={'type':'string','enum':[*ids,'none'],'description':'String key ID for unlocking (for example \"1\", not 1); \"none\" only for an already-unlocked door.'}
  toggle=EXPLICIT_COLOR_TOGGLE if tool_wording=='color-only' else EXPLICIT_TOGGLE
  if mode=='relative':
   result=tool('step','left/right turn 90 degrees in place; forward moves one tile in the facing direction. '+MOVE+' pickup: '+EXPLICIT_PICKUP+' toggle: '+toggle+' The door must be directly ahead. Include key only for pickup or toggle; omit key for left, right or forward.',
       {'action':{'type':'string','enum':list(RELATIVE)},'key':use_key})
   schema=result['function']['parameters'];schema['required']=['action']
   schema['allOf']=[{'if':{'properties':{'action':{'enum':['pickup','toggle']}}},'then':{'required':['key']},'else':{'not':{'required':['key']}}},
       {'if':{'properties':{'action':{'enum':['pickup']}}},'then':{'properties':{'key':key}}}]
   return [result]
  if mode!='absolute':raise ValueError('Unknown action mode')
  return [*(tool(d,'Move one tile '+d+' on the map. '+MOVE,{}) for d in DIRECTIONS),
      tool('pickup',EXPLICIT_PICKUP,{'key':key}),
      tool('use',toggle+' Specify the adjacent map direction.',{'direction':{'type':'string','enum':list(DIRECTIONS)},'key':use_key})]
 toggle=TOGGLE if reusable_master else LEGACY_TOGGLE
 if mode=='relative':
  return [tool('step','left/right turn 90 degrees in place; forward moves one tile in the facing direction. '+MOVE+' pickup: '+PICKUP+' toggle: '+toggle+' In this mode the door must be directly ahead.',{'action':{'type':'string','enum':list(RELATIVE)}})]
 if mode!='absolute':raise ValueError('Unknown action mode')
 direction={'type':'string','enum':list(DIRECTIONS)}
 if six_tools:
  return [*(tool(d,'Move one tile '+d+' on the map. '+MOVE,{}) for d in DIRECTIONS),tool('pickup',PICKUP,{}),tool('use',toggle+' Specify the adjacent map direction.',{'direction':direction})]
 return [tool('move','Move one tile in the specified map direction, regardless of prior movement. '+MOVE,{'direction':direction}),tool('pickup',PICKUP,{}),tool('toggle',toggle+' Specify the adjacent map direction.',{'direction':direction})]
def encode_action(mode,action,*,six_tools=True,explicit_keys=False):
 if explicit_keys:
  operation,key=split_explicit_action(action)
  if mode=='relative':return 'step',{'action':operation,**({'key':key} if key is not None else {})}
  if operation=='pickup':return 'pickup',{'key':key}
  if operation.startswith('toggle_'):return 'use',{'direction':operation[7:],'key':key}
  return operation,{}
 if mode=='relative':return 'step',{'action':action}
 if action=='pickup':return 'pickup',{}
 if action.startswith('toggle_'):return ('use' if six_tools else 'toggle'),{'direction':action[7:]}
 return (action,{}) if six_tools else ('move',{'direction':action})
def decode_action(mode,name,args,*,six_tools=True,explicit_keys=False,key_ids=None):
 from experiments.action_protocol import parse_action
 import json
 parse_action(json.dumps({'name':name,'args':args}),tools_for(mode,six_tools=six_tools,explicit_keys=explicit_keys,key_ids=key_ids))
 if explicit_keys:
  if mode=='relative':
   action=args['action'];needs_key=action in ('pickup','toggle')
   if needs_key != ('key' in args):raise ValueError('key is required only for pickup/toggle and must be omitted for movement')
   if action=='pickup' and args['key']=='none':raise ValueError('pickup requires a key ID, not none')
   return action+(':'+args['key'] if needs_key else '')
  if name=='pickup':return 'pickup:'+args['key']
  if name=='use':return 'toggle_'+args['direction']+':'+args['key']
  return name
 if mode=='relative':return args['action']
 if six_tools:return 'toggle_'+args['direction'] if name=='use' else name
 return 'pickup' if name=='pickup' else 'toggle_'+args['direction'] if name=='toggle' else args['direction']
