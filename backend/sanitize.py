import re

files = ['src/utils/image_generator.py', 'src/utils/video_assembler.py', 'src/agents/assets.py']
replacements = {
    '—': '-', '…': '...', '✓': 'OK', '→': '->', '×': 'x', '──': '--', '─': '-'
}

for f in files:
    with open(f, 'r', encoding='utf-8') as file:
        content = file.read()
    
    for k, v in replacements.items():
        content = content.replace(k, v)
    
    # Replace any remaining non-ASCII characters with a hyphen
    content = re.sub(r'[^\x00-\x7F]', '-', content)
    
    with open(f, 'w', encoding='utf-8') as file:
        file.write(content)
print('Sanitized Python files.')
