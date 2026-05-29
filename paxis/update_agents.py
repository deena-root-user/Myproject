import re, sys

file_path = "paxis.py"
try:
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
except Exception as e:
    print(e)
    sys.exit(1)

# 1. Update the AI Prompt
prompt_old = r'"   \(To read a file safely in segments, MUST use EXACTLY this format: <<READ_FILE_CHUNK>> path offset_lines limit_lines <<END>>\)\\n"(.*?)"   \(To perform passive Subdomain Enumeration, MUST use EXACTLY this format: <<SUB_ENUM>> target_domain <<END>>\)\\n"'

prompt_new = r'''"   (To read a file safely in segments, MUST use EXACTLY this format: <<READ_FILE_CHUNK>> path offset_lines limit_lines <<END>>)\n"
"   (To launch an automated exploit tool cleanly, MUST use EXACTLY this format: <<EXPLOIT>> tool options target <<END>>)\n"
"   (To dispatch a background agent to do work asynchronously, MUST use EXACTLY this format: <<SPAWN_WORKER>> worker_type target_data <<END>>)\n"
"   Valid worker_types for <<SPAWN_WORKER>> are:\n"
"     - port_scan (target: host start_port-end_port)\n"
"     - crawl (target: url)\n"
"     - dir_brute (target: url)\n"
"     - vuln_scan (target: url)\n"
"     - sub_enum (target: domain)\n"
"     - osint (target: query)\n"
"     - js_mapper (target: url)\n"
"     - tech_detect (target: url)\n"
"     - waf_detect (target: url)\n"'''

content = re.sub(prompt_old, lambda _: prompt_new, content, count=1, flags=re.DOTALL)

# 2. Update Regex bindings
regex_old = r'# Check for Native Port Scan\s*scan_match = re\.search\(.*?# Check for OSINT lookup\s*osint_match = re\.search\(r\'<<OSINT>>\(\.\*\?\)<<END>>\', ai_full_response, re\.DOTALL\)'

regex_new = r'''# Check for Unified Spawning
        spawn_match = re.search(r'<<SPAWN_WORKER>>(.*?)<<END>>', ai_full_response, re.DOTALL)'''

content = re.sub(regex_old, lambda _: regex_new, content, count=1, flags=re.DOTALL)

# 3. Add the actual new worker implementations in the run_swarm_worker function
worker_block_old = r'elif worker_type == "osint":.*?output_text = f"OSINT fingerprinting started on \{target\}\."\s*else:'

worker_block_new = r'''elif worker_type == "osint":
                            output_text = f"OSINT fingerprinting started on {target}."
                            
                        elif worker_type == "tech_detect":
                            target_url = target if target.startswith('http') else 'http://' + target
                            try:
                                r = requests.get(target_url, timeout=10, verify=False)
                                headers = dict(r.headers)
                                server = headers.get('Server', 'Unknown')
                                powered_by = headers.get('X-Powered-By', 'Unknown')
                                cookies = ", ".join([c.name for c in r.cookies])
                                tech_list = []
                                if 'PHP' in powered_by or 'PHPSESSID' in cookies: tech_list.append('PHP')
                                if 'Express' in powered_by or 'connect.sid' in cookies: tech_list.append('Node.js (Express)')
                                if 'Laravel' in cookies or 'laravel_session' in cookies: tech_list.append('Laravel')
                                if 'Django' in server or 'csrftoken' in cookies: tech_list.append('Django')
                                if 'nginx' in server.lower(): tech_list.append('Nginx')
                                if 'apache' in server.lower(): tech_list.append('Apache')
                                if 'iis' in server.lower(): tech_list.append('IIS')
                                output_text = f"Tech Detection on {target_url}\nServer: {server}\nPowered-By: {powered_by}\nProbable Tech Stack: {', '.join(tech_list) if tech_list else 'Unknown'}"
                            except Exception as e:
                                output_text = f"Tech Detect failed: {e}"
                                
                        elif worker_type == "waf_detect":
                            target_url = target if target.startswith('http') else 'http://' + target
                            if target_url.endswith('/'): target_url = target_url[:-1]
                            try:
                                payloads = [
                                    ("SQLi Test", "/?id=1' OR 1=1--"),
                                    ("XSS Test", "/?q=<script>alert(1)</script>"),
                                    ("LFI Test", "/?page=../../../../etc/passwd")
                                ]
                                results = []
                                for name, pl in payloads:
                                    req_url = f"{target_url}{pl}"
                                    r = requests.get(req_url, timeout=10, verify=False)
                                    if r.status_code in [403, 406, 501, 429]:
                                        waf_name = "Generic WAF/IPS"
                                        if 'cloudflare' in r.headers.get('Server', '').lower() or 'cf-ray' in r.headers: waf_name = "Cloudflare"
                                        elif 'awselb' in dict(r.cookies).keys(): waf_name = "AWS WAF"
                                        elif 'incapsula' in dict(r.cookies).keys() or 'X-Iinfo' in r.headers: waf_name = "Imperva"
                                        elif 'akamai' in r.headers.get('Server', '').lower(): waf_name = "Akamai"
                                        results.append(f"{name}: BLOCKED (Status {r.status_code}) -> Likely {waf_name}")
                                    else:
                                        results.append(f"{name}: Passed (Status {r.status_code})")
                                output_text = f"WAF Detection completed for {target_url}:\n" + "\n".join(results)
                            except Exception as e:
                                output_text = f"WAF Detect failed: {e}"
                                
                        elif worker_type == "js_mapper":
                            target_url = target if target.startswith('http') else 'http://' + target
                            try:
                                from urllib.parse import urljoin
                                r = requests.get(target_url, timeout=10, verify=False)
                                scripts = list(set(re.findall(r'src=[\'"]?([^\'" >]+\.js[^\'" >]*)', r.text)))
                                full_urls = [urljoin(target_url, s) for s in scripts]
                                secrets_found = []
                                for js_url in full_urls[:10]: # Limit to top 10 for safety
                                    try:
                                        js_r = requests.get(js_url, timeout=5, verify=False)
                                        js_content = js_r.text
                                        if re.search(r'(api_key|apikey|secret|token|authorization)\s*[:=]\s*[\'"][A-Za-z0-9_\-]{10,}[\'"]', js_content, re.IGNORECASE):
                                            matched = re.findall(r'(api_key|apikey|secret|token|authorization)\s*[:=]\s*([\'"][A-Za-z0-9_\-]{10,}[\'"])', js_content, re.IGNORECASE)
                                            secrets_found.append(f"Secret matched in {js_url}: {matched}")
                                    except: pass
                                if secrets_found:
                                    output_text = f"JS Mapper found secrets!\n" + "\n".join(secrets_found)
                                else:
                                    output_text = f"JS Mapper extracted {len(full_urls)} JS files but found no obvious secrets."
                            except Exception as e:
                                output_text = f"JS Mapper failed: {e}"
                        else:'''

content = re.sub(worker_block_old, lambda _: worker_block_new, content, count=1, flags=re.DOTALL)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("Replacement successful")
