import re

# 1. Patch index.html
html_path = 'templates/index.html'
with open(html_path, 'r', encoding='utf-8') as f:
    html = f.read()

html_old = r'<label for="model-select">Select Model:</label>\s*<select id="model-select"></select>'
html_new = r'''<label for="planner-model-select">Planner Model (Strategy):</label>
        <select id="planner-model-select"></select>
        <label for="executor-model-select" style="margin-top: 10px; display: block;">Executor Model (Action):</label>
        <select id="executor-model-select"></select>'''

html = re.sub(html_old, lambda _: html_new, html, count=1)
with open(html_path, 'w', encoding='utf-8') as f: f.write(html)

# 2. Patch script.js
js_path = 'static/js/script.js'
with open(js_path, 'r', encoding='utf-8') as f:
    js = f.read()

js_old_select = r"const modelSelect = document\.getElementById\('model-select'\);"
js_new_select = r'''const plannerModelSelect = document.getElementById('planner-model-select');
const executorModelSelect = document.getElementById('executor-model-select');'''
js = re.sub(js_old_select, lambda _: js_new_select, js)

js_new_fetch = r'''plannerModelSelect.innerHTML = '';
          executorModelSelect.innerHTML = '';
          tags.forEach(tag => {
            const opt1 = document.createElement('option');
            opt1.value = tag; opt1.textContent = tag;
            plannerModelSelect.appendChild(opt1);
            
            const opt2 = document.createElement('option');
            opt2.value = tag; opt2.textContent = tag;
            executorModelSelect.appendChild(opt2);
          });'''
js = re.sub(r"modelSelect\.innerHTML = '';.*?modelSelect\.appendChild\(option\);\s*\}", lambda _: js_new_fetch, js, flags=re.DOTALL)

js = js.replace("const modelName = modelSelect.value;", "const modelName = plannerModelSelect.value + '|' + executorModelSelect.value;")

with open(js_path, 'w', encoding='utf-8') as f: f.write(js)

# 3. Patch paxis.py
py_path = 'paxis.py'
with open(py_path, 'r', encoding='utf-8') as f:
    py = f.read()

py_old = r'        payload = \{\s*"model": model_name,'
py_new = r'''        planner_model, executor_model = model_name.split('|') if '|' in model_name else (model_name, model_name)
        
        is_planner_turn = False
        if len(history) <= 3:
            is_planner_turn = True
        else:
            last_msg = history[-1].get('content', '')
            if "[BUG FOUND]" in last_msg or "failed:" in last_msg.lower() or "error:" in last_msg.lower() or "not found" in last_msg.lower():
                is_planner_turn = True
                
        active_model = planner_model if is_planner_turn else executor_model
        
        if is_planner_turn:
            turn_directive = "\n\nCRITICAL ROLE OVERRIDE: You are the STRATEGIC PLANNER. Analyze the state and write your high level attack strategy. DO NOT output a tool command. Let the Executor run the tools."
        else:
            turn_directive = "\n\nCRITICAL ROLE OVERRIDE: You are the TACTICAL EXECUTOR. Read the Planner's current strategy and output exactly ONE tool command (e.g. <<SPAWN_WORKER>> worker target <<END>>) to actively advance the plan. DO NOT write thoughts."
            
        history[0]['content'] += turn_directive
        
        yield f"\n\n*🧠 Dual-Brain Switched to: {'STRATEGIC PLANNER ('+active_model+')' if is_planner_turn else 'TACTICAL EXECUTOR ('+active_model+')'}*\n"

        payload = {
            "model": active_model,'''

py = re.sub(py_old, lambda _: py_new, py, count=1)
with open(py_path, 'w', encoding='utf-8') as f: f.write(py)

print("Replacement successful")
