import io
import os
import sys
import re
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

WHATSAPP_INVITE_PREFIX = "https://chat.whatsapp.com/"

def normalize_url(url):
    """
    Cleans a submitted group URL.

    - Strips surrounding whitespace.
    - For WhatsApp invite links, drops the query string and the fragment.
      Share links often carry tracking parameters such as "?s=cl&p=i&mlu=0".
    - Leaves every other platform's URL unchanged apart from the strip.
    """
    if not isinstance(url, str):
        return url

    cleaned = url.strip()
    if not cleaned.startswith(WHATSAPP_INVITE_PREFIX):
        return cleaned

    for separator in ("?", "#"):
        cleaned = cleaned.split(separator, 1)[0]
    return cleaned

def parse_issue_body(body):
    """
    Parses the markdown body of the issue form.
    Returns a dictionary with the extracted fields.
    """
    data = {}
    # Split by H3 headers
    sections = re.split(r'^###\s+', body, flags=re.MULTILINE)

    for section in sections:
        if not section.strip():
            continue

        lines = section.strip().split('\n')
        header = lines[0].strip()
        content = '\n'.join(lines[1:]).strip()

        if content == "_No response_":
            content = None

        if header == "Group Name":
            data['name'] = content
        elif header == "Platform":
            data['platform'] = content.lower() if content else None
        elif header == "URL":
            data['url'] = normalize_url(content) if content else None
        elif header == "Continent":
            data['continent'] = content
        elif header == "Country Code":
            data['country_id'] = content.upper() if content else None
        elif header == "City":
            data['city'] = content
        elif header == "Language Code":
            data['language_id'] = content.lower() if content else None
        elif header == "Commercial":
            # Checkbox handling: "- [x] This is a commercial group"
            data['commercial'] = "[x]" in content if content else False
        elif header == "Tags":
            if content:
                # Split by comma and strip whitespace
                tags = [t.strip() for t in content.split(',') if t.strip()]
                data['tags'] = tags
            else:
                data['tags'] = []
        elif header == "Additional Information":
            data['description'] = content

    return data

def create_group_entry(parsed_data):
    """
    Converts parsed data into the schema format.
    """
    group = CommentedMap()
    group['name'] = parsed_data.get('name')
    group['platform'] = parsed_data.get('platform')
    group['url'] = normalize_url(parsed_data.get('url'))

    # Locations
    location = CommentedMap()
    if parsed_data.get('continent'):
        location['continent'] = parsed_data['continent']
    if parsed_data.get('country_id'):
        location['country_id'] = parsed_data['country_id']
    if parsed_data.get('city'):
        location['city'] = parsed_data['city']

    if location:
        group['locations'] = [location]

    # Optional fields
    if parsed_data.get('language_id'):
        group['language_id'] = parsed_data['language_id']

    if parsed_data.get('commercial'):
        group['commercial'] = True

    if parsed_data.get('tags'):
        group['tags'] = parsed_data['tags']

    if parsed_data.get('description'):
        group['description'] = parsed_data['description']

    return group

def append_group(file_path, group):
    """
    Appends the group to the end of the file as text.

    Loading and dumping the whole file would reformat entries that did not
    change, so only the new entry is written.
    """
    yaml = YAML()
    yaml.width = 4096
    yaml.indent(mapping=2, sequence=4, offset=2)
    buffer = io.StringIO()
    yaml.dump({'groups': [group]}, buffer)
    entry = buffer.getvalue().split('\n', 1)[1]

    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    if content and not content.endswith('\n'):
        content += '\n'
    updated = content + entry

    # The append is only correct when "groups" is the last key in the file.
    before = (YAML(typ='safe').load(content) or {}).get('groups') or []
    after = (YAML(typ='safe').load(updated) or {}).get('groups') or []
    if len(after) != len(before) + 1 or after[-1]['url'] != group['url']:
        raise ValueError(f"Could not append the group to {file_path}")

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(updated)

def main():
    issue_body = os.environ.get('ISSUE_BODY')
    if not issue_body:
        print("No issue body provided.")
        sys.exit(1)

    parsed_data = parse_issue_body(issue_body)

    # Basic validation
    if not parsed_data.get('name') or not parsed_data.get('url'):
        print("Missing required fields (Name or URL).")
        sys.exit(1)

    new_group = create_group_entry(parsed_data)

    append_group('data.yaml', new_group)

    print(f"Added group: {new_group['name']}")

if __name__ == "__main__":
    main()
