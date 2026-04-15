"""
filters.py - Pre-AI email filter layer.

Filters out unwanted emails BEFORE they are sent to Claude,
saving tokens and reducing noise.

Config format (in config.json):
{
    "filters": [
        {
            "name": "OnlyFans",                // friendly name for logging
            "match": "any",                    // "any" (default) or "all"
            "from_contains": ["onlyfans.com"], // substrings in From header (case-insensitive)
            "from_domain": ["onlyfans.com"],   // exact domain match on sender
            "subject_contains": ["promo"],     // substrings in Subject (case-insensitive)
            "subject_regex": "^\\[AD\\]"       // regex on Subject
        },
        ...
    ]
}

Each rule needs AT LEAST one of: from_contains, from_domain,
subject_contains, subject_regex. All lists are OR'd within a field.
Between fields, the rule's "match" controls AND/OR:
  - "any" (default): email is filtered if ANY field matches
  - "all": email is filtered only if ALL specified fields match
"""

import re


def _get_sender_domain(from_header: str) -> str:
    """Extract domain from 'Name <user@domain.com>' style header."""
    if not from_header:
        return ''
    m = re.search(r'@([A-Za-z0-9.\-]+)', from_header)
    return m.group(1).lower() if m else ''


def _rule_matches(email: dict, rule: dict) -> bool:
    """Return True if a single rule matches the email."""
    from_header = (email.get('from') or '').lower()
    subject = (email.get('subject') or '').lower()
    sender_domain = _get_sender_domain(from_header)

    match_mode = rule.get('match', 'any').lower()
    results = []  # list of (field_specified, field_matched)

    if 'from_contains' in rule:
        patterns = rule['from_contains']
        if isinstance(patterns, str):
            patterns = [patterns]
        matched = any(p.lower() in from_header for p in patterns)
        results.append(matched)

    if 'from_domain' in rule:
        patterns = rule['from_domain']
        if isinstance(patterns, str):
            patterns = [patterns]
        matched = any(
            sender_domain == p.lower() or sender_domain.endswith('.' + p.lower())
            for p in patterns
        )
        results.append(matched)

    if 'subject_contains' in rule:
        patterns = rule['subject_contains']
        if isinstance(patterns, str):
            patterns = [patterns]
        matched = any(p.lower() in subject for p in patterns)
        results.append(matched)

    if 'subject_regex' in rule:
        try:
            matched = bool(re.search(rule['subject_regex'], email.get('subject') or '', re.IGNORECASE))
        except re.error:
            matched = False
        results.append(matched)

    if not results:
        return False  # no conditions -> never match (safer than matching everything)

    if match_mode == 'all':
        return all(results)
    return any(results)


def apply_filters(emails: list, filter_rules: list) -> tuple:
    """
    Apply filter rules to the email list.

    Returns (kept_emails, filtered_emails) where filtered_emails
    is the list of emails that were excluded, annotated with
    the rule name that matched.
    """
    if not filter_rules:
        return emails, []

    kept = []
    filtered = []

    for em in emails:
        matched_rule = None
        for rule in filter_rules:
            if _rule_matches(em, rule):
                matched_rule = rule.get('name', 'unnamed')
                break
        if matched_rule:
            em_copy = dict(em)
            em_copy['_filtered_by'] = matched_rule
            filtered.append(em_copy)
        else:
            kept.append(em)

    return kept, filtered


DEFAULT_FILTERS = [
    {
        "name": "OnlyFans",
        "from_contains": ["onlyfans.com", "onlyfans"]
    },
    {
        "name": "Twitter/X",
        "from_contains": ["@twitter.com", "@x.com", "info@twitter", "info@x.com"],
        "from_domain": ["twitter.com", "x.com"]
    },
    {
        "name": "Kaggle",
        "from_contains": ["kaggle.com", "noreply@kaggle"],
        "from_domain": ["kaggle.com"]
    }
]
