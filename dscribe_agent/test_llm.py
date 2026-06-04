import llm_client
import traceback

try:
    result = llm_client.chat([{'role': 'user', 'content': 'Say hello in 3 words'}])
    print('Result:', result)
    if result['content']:
        print('SUCCESS! Response:', result['content'])
    else:
        print('ERROR:', result.get('error', 'Unknown'))
except Exception as e:
    print('EXCEPTION:', e)
    traceback.print_exc()
