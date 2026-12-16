"""Presentation instructions for reviewed meeting recaps."""

FORMATS = {
    'general': '',
    'one-to-one': 'Organize around feedback, expectations, agreements and follow-ups. Keep the two perspectives distinct.',
    'interview': 'Organize around questions, answers, concrete examples, evidence and open questions.',
    'learning': 'Organize around concepts, worked examples, procedures and practical takeaways.',
    'strategy': 'Organize around objectives, assumptions, trade-offs, decisions and unresolved disagreements.',
}


def meeting_type(value='general'):
    if not isinstance(value, str) or value not in FORMATS:
        raise ValueError('Choose a supported meeting type')
    return value
