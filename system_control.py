"""Administrator-facing SMARTINI's controls and resource readout."""

import operating_policy
import resource_monitor
import traffic_control
import worker_lifecycle


def status(root, worker_alive):
    return {**worker_lifecycle.status(root), 'slot_busy': traffic_control.slot_busy(root),
            'worker_alive': worker_alive, 'modes': list(operating_policy.MODES)}


def snapshot(root, *, worker_alive):
    measured = resource_monitor.snapshot(root)
    return {
        'state': status(root, worker_alive),
        'observed_at': measured['observed_at'],
        'cpu': measured['cpu'],
        'memory': measured['memory'],
        'disk': measured['disk']['reading'],
        'gpu': measured['gpu']['devices'],
        'ollama': measured['ollama']['reading'],
    }


def apply(root, request, *, worker_alive):
    if not isinstance(request, dict) or request.get('acknowledge') is not True:
        raise ValueError('Confirm the system control action.')
    action = request.get('action')
    if action == 'set-mode' and set(request) == {'action', 'acknowledge', 'mode'}:
        mode = request['mode']
        if not isinstance(mode, str) or mode not in operating_policy.MODES:
            raise ValueError('Select a supported operating mode.')
        operating_policy.set_mode(root, mode)
        message = 'Operating mode saved.'
    elif action in ('drain', 'resume') and set(request) == {'action', 'acknowledge'}:
        worker_lifecycle.set_draining(root, action == 'drain')
        message = ('Maintenance hold requested. Running work can finish.'
                   if action == 'drain' else 'Maintenance hold cleared.')
    else:
        raise ValueError('Choose an available system control action.')
    return {'state': status(root, worker_alive), 'message': message}
