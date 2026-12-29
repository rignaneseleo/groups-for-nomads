import sys
import os
import pytest
from ruamel.yaml.comments import CommentedMap

# Add the scripts directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '.github', 'scripts')))

import process_new_group

def test_parse_issue_body_basic():
    body = """
### Group Name
My Awesome Group

### Platform
Telegram

### URL
https://t.me/awesomegroup
"""
    expected = {
        'name': 'My Awesome Group',
        'platform': 'telegram',
        'url': 'https://t.me/awesomegroup'
    }
    assert process_new_group.parse_issue_body(body) == expected

def test_parse_issue_body_full():
    body = """
### Group Name
Chiang Mai Nomads

### Platform
WhatsApp

### URL
https://chat.whatsapp.com/12345

### Continent
Asia

### Country Code
TH

### City
Chiang Mai

### Language Code
en

### Commercial
- [x] This is a commercial group

### Tags
coworking, social, hiking

### Additional Information
Great group!
"""
    result = process_new_group.parse_issue_body(body)

    assert result['name'] == 'Chiang Mai Nomads'
    assert result['platform'] == 'whatsapp'
    assert result['url'] == 'https://chat.whatsapp.com/12345'
    assert result['continent'] == 'Asia'
    assert result['country_id'] == 'TH'
    assert result['city'] == 'Chiang Mai'
    assert result['language_id'] == 'en'
    assert result['commercial'] is True
    assert result['tags'] == ['coworking', 'social', 'hiking']
    assert result['description'] == 'Great group!'

def test_parse_issue_body_empty_sections():
    body = """
### Group Name
Minimal Group

### Platform
Discord

### URL
https://discord.gg/minimal

### City
_No response_
"""
    result = process_new_group.parse_issue_body(body)
    assert result['name'] == 'Minimal Group'
    assert result['platform'] == 'discord'
    assert result['city'] is None

def test_create_group_entry():
    parsed_data = {
        'name': 'Test Group',
        'platform': 'slack',
        'url': 'https://slack.com/test',
        'continent': 'Europe',
        'country_id': 'DE',
        'commercial': False,
        'tags': ['tech']
    }

    entry = process_new_group.create_group_entry(parsed_data)

    assert isinstance(entry, CommentedMap)
    assert entry['name'] == 'Test Group'
    assert entry['platform'] == 'slack'
    assert entry['url'] == 'https://slack.com/test'
    assert len(entry['locations']) == 1
    assert entry['locations'][0]['continent'] == 'Europe'
    assert entry['locations'][0]['country_id'] == 'DE'
    assert 'commercial' not in entry # False values usually omitted or check implementation
    # checking implementation: if parsed_data.get('commercial'): group['commercial'] = True. So if False, it is omitted.
    assert entry['tags'] == ['tech']

def test_normalize_url_strips_whatsapp_query_string():
    dirty = "  https://chat.whatsapp.com/FWEY69OKifAHekP09izaQe?s=cl&p=i&mlu=0  "
    assert (
        process_new_group.normalize_url(dirty)
        == "https://chat.whatsapp.com/FWEY69OKifAHekP09izaQe"
    )


def test_normalize_url_strips_whatsapp_fragment():
    dirty = "https://chat.whatsapp.com/ABC123#share"
    assert process_new_group.normalize_url(dirty) == "https://chat.whatsapp.com/ABC123"


def test_normalize_url_keeps_other_platform_query_strings():
    url = " https://example.com/group?ref=nomads "
    assert process_new_group.normalize_url(url) == "https://example.com/group?ref=nomads"


def test_parse_issue_body_cleans_whatsapp_url():
    body = """
### Group Name
Goings on in Granada

### Platform
WhatsApp

### URL
https://chat.whatsapp.com/FWEY69OKifAHekP09izaQe?s=cl&p=i&mlu=0
"""
    result = process_new_group.parse_issue_body(body)
    assert result['url'] == "https://chat.whatsapp.com/FWEY69OKifAHekP09izaQe"


def test_create_group_entry_cleans_whatsapp_url():
    entry = process_new_group.create_group_entry(
        {
            'name': 'Goings on in Granada',
            'platform': 'whatsapp',
            'url': 'https://chat.whatsapp.com/FWEY69OKifAHekP09izaQe?s=cl',
        }
    )
    assert entry['url'] == "https://chat.whatsapp.com/FWEY69OKifAHekP09izaQe"


def test_create_group_entry_commercial():
    parsed_data = {
        'name': 'Commercial Group',
        'platform': 'web',
        'url': 'https://example.com',
        'commercial': True
    }
    entry = process_new_group.create_group_entry(parsed_data)
    assert entry['commercial'] is True


LONG_NAME = "A long group name that goes past eighty characters: | Playa | Cancun | Tulum | Merida"


def _new_group():
    return process_new_group.create_group_entry(
        {"name": LONG_NAME, "platform": "instagram", "url": "https://example.com/new"}
    )


def test_append_group_leaves_existing_entries_unchanged(tmp_path):
    path = tmp_path / "data.yaml"
    before = f'groups:\n  - name: "{LONG_NAME}"\n\n    url: https://example.com/old'
    path.write_text(before, encoding="utf-8")

    process_new_group.append_group(path, _new_group())

    after = path.read_text(encoding="utf-8")
    assert after == before + (
        f"\n  - name: '{LONG_NAME}'\n"
        "    platform: instagram\n"
        "    url: https://example.com/new\n"
    )


def test_append_group_rejects_file_where_groups_is_not_last(tmp_path):
    path = tmp_path / "data.yaml"
    before = "groups:\n  - name: a\n    url: https://example.com/old\nother:\n  - name: b\n"
    path.write_text(before, encoding="utf-8")

    with pytest.raises(ValueError):
        process_new_group.append_group(path, _new_group())

    assert path.read_text(encoding="utf-8") == before
