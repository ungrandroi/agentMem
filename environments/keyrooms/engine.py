"""Reusable KeyRooms entry point and offline route certification."""
from copy import deepcopy
from environments.runner import create as create_environment
from experiments.keyrooms.core import Scene, with_explicit_keys
from experiments.keyrooms.scenario_design import generate_layout
from experiments.keyrooms.solver import solve


def create_engine(*, seed=0, rooms=4, kind='backtracking', rule_id=None, scene=None):
    """Create absolute-movement, explicit-key KeyRooms without a task budget.

    A supplied scene takes precedence over generation options. Purple keys are
    reusable; ordinary keys are consumed when unlocking. Rules never block an
    otherwise executable move. Only current-room observations reach the model.
    """
    data = deepcopy(scene) if scene is not None else generate_layout(seed, rooms, kind).data
    return create_environment('keyrooms', rule_id=rule_id, scene=with_explicit_keys(data))


def certify_routes(env, *, timeout=20):
    """Return exact shortest routes or explicit solver uncertainty, offline.

    `unreachable` certifies no route. A timeout is not an unsolvability claim.
    These certificates are not injected into model observations or prompts.
    """
    scene = Scene(deepcopy(env.engine.scene.data), 'absolute')
    return {'ordinary_keys': solve(scene, False, timeout=timeout),
            'purple_key_allowed': solve(scene, True, timeout=timeout)}
