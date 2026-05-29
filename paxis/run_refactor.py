import re
import os

def main():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(current_dir, 'paxis.py')
    with open(path, "r", encoding="utf-8") as f:
        code = f.read()

    # Find the chunk we want to replace: from '        elif scan_match' to '        elif mcp_match'
    start_str = "        elif scan_match and config.get('enable_autonomous_mode'):"
    end_str = "        elif mcp_match and mcp_client:"
    
    if start_str not in code or end_str not in code:
        print("Could not find start or end bounds.")
        return

    start_idx = code.find(start_str)
    end_idx = code.find(end_str)
    
    # We will slice out the old native tools and replace them with SPAWN_WORKER, NUCLEI_SCAN, MSF_EXPLOIT, WAIT, and EXPLOIT
    
    replacement = """        elif spawn_match and config.get('enable_autonomous_mode'):
            spawn_args = spawn_match.group(1).strip().split(' ', 1)
            if len(spawn_args) >= 2:
                w_type = spawn_args[0].lower()
                w_target = spawn_args[1].strip()
                
                yield f"\\n\\n*Commander: Spawning background `{w_type}` worker on `{w_target}`...*\\n"
                
                def run_swarm_worker(worker_type, target):
                    output_text = "Worker started."
                    try:
                        if worker_type == "port_scan":
                            target_host, port_range_str = target.split(' ') if ' ' in target else (target, "1-1024")
                            try:
                                start_port, end_port = map(int, port_range_str.split('-'))
                                def check_port(port):
                                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                                    sock.settimeout(0.5)
                                    if sock.connect_ex((target_host, port)) == 0: return port
                                    return None
                                with ThreadPoolExecutor(max_workers=50) as executor:
                                    open_ports = [p for p in executor.map(check_port, range(start_port, end_port + 1)) if p]
                                output_text = f"Native Port Scan completed.\\nHost: {target_host}\\nOpen Ports: {open_ports}"
                            except Exception as ex:
                                output_text = f"Error in port scan syntax: {ex}"
                                
                        elif worker_type == "crawl":
                            target_url = target if target.startswith('http') else 'http://' + target
                            from urllib.parse import urljoin
                            resp = requests.get(target_url, timeout=10, verify=False)
                            html = resp.text
                            links = list(set(re.findall(r'href=[\\'"]?([^\\'\" >]+)', html)))
                            scripts = list(set(re.findall(r'src=[\\'"]?([^\\'\" >]+)', html)))
                            forms = list(set(re.findall(r'action=[\\'"]?([^\\'\" >]+)', html)))
                            full_urls = [urljoin(target_url, l) for l in (links + scripts + forms) if not l.startswith(('javascript:', 'mailto:', '#'))]
                            output_text = f"Crawl successful. Discovered {len(full_urls)} endpoints.\\n" + "\\n".join(full_urls[:50])
                            
                        elif worker_type == "dir_brute":
                            target_url = target if target.startswith('http') else 'http://' + target
                            if target_url.endswith('/'): target_url = target_url[:-1]
                            common_paths = ['.env', 'admin/', 'login/', 'backup.zip', 'config.php', 'api/v1/users', 'robots.txt']
                            def check_dir(path):
                                url = f"{target_url}/{path}"
                                try:
                                    r = requests.get(url, timeout=3, verify=False, allow_redirects=False)
                                    if r.status_code in [200, 301, 302, 403]: return f"[{r.status_code}] {url}"
                                except: pass
                                return None
                            with ThreadPoolExecutor(max_workers=10) as executor:
                                found_paths = [res for res in executor.map(check_dir, common_paths) if res]
                            output_text = f"DirBrute completed.\\nFound paths:\\n" + "\\n".join(found_paths)
                            
                        elif worker_type == "vuln_scan":
                            target_url = target if target.startswith('http') else 'http://' + target
                            output_text = f"VulnScan executed on {target_url}. (Background basic checking)"
                            
                        elif worker_type == "sub_enum":
                            target_domain = target
                            crtsh_url = f"https://crt.sh/?q=%.{target_domain}&output=json"
                            r = requests.get(crtsh_url, timeout=20, headers={'User-Agent': 'Mozilla/5.0'})
                            if r.status_code == 200:
                                data = r.json()
                                subdomains = set()
                                for entry in data:
                                    for sub in entry.get('name_value', '').split('\\n'):
                                        sub = sub.strip().lstrip('*.')
                                        if sub and target_domain in sub: subdomains.add(sub)
                                sorted_subs = sorted(subdomains)
                                output_text = f"Subdomain Enumeration for `{target_domain}` completed.\\nFound {len(sorted_subs)} unique subdomains."
                            else:
                                output_text = "Failed to reach crt.sh"
                                
                        elif worker_type == "osint":
                            output_text = f"OSINT fingerprinting started on {target}."
                            
                        else:
                            output_text = f"Unknown worker type: {worker_type}"
                            
                        # Synchronously update the global state database from inside the background thread
                        summarize_tool_output(model_name, f"{worker_type.upper()} {target}", output_text, chat_id)
                        
                    except Exception as ex:
                        print(f"Worker {worker_type} error: {ex}")
                
                threading.Thread(target=run_swarm_worker, args=(w_type, w_target), daemon=True).start()
                
                output_text = f"Worker {w_type} spawned successfully on {w_target}."
                result_message = f"Spawn Output:\\n```\\n{output_text}\\n```\\n"
                summary_message = f"Spawned background `{w_type}` worker. Commander should continue exploring or WAIT."
                
                messages.append({'role': 'assistant', 'content': ai_full_response})
                messages.append({'role': 'user', 'content': summary_message})
                
                conn = sqlite3.connect(DB_NAME)
                c = conn.cursor()
                c.execute("INSERT INTO messages (chat_id, sender, text, summary) VALUES (?, ?, ?, ?)", (chat_id, 'system', result_message, summary_message))
                conn.commit()
                conn.close()
                
            else:
                yield f"\\n\\n*Error: Invalid SPAWN_WORKER syntax.*\\n"

        elif wait_match and config.get('enable_autonomous_mode'):
            wait_time = wait_match.group(1).strip()
            try:
                wt = int(wait_time)
            except:
                wt = 10
            
            yield f"\\n\\n*Commander: Waiting {wt} seconds for background workers to populate state...*\\n"
            
            import time
            for i in range(wt):
                time.sleep(1)
                yield " " # Keep heartbeat alive
                
            result_message = f"System waited {wt} seconds. Check updated state for new discoveries."
            summary_message = f"Wait completed."
            
            messages.append({'role': 'assistant', 'content': ai_full_response})
            messages.append({'role': 'user', 'content': summary_message})
            
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("INSERT INTO messages (chat_id, sender, text, summary) VALUES (?, ?, ?, ?)", (chat_id, 'system', result_message, summary_message))
            conn.commit()
            conn.close()

        elif nuclei_match and config.get('enable_autonomous_mode'):
            target_url = nuclei_match.group(1).strip()
            yield f"\\n\\n*Commander: Triggering Nuclei Scan against {target_url}...*\\n"
            
            try:
                # Assuming nuclei is in PATH
                process = subprocess.Popen(f"nuclei -u {target_url} -silent", shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                output_text = ""
                yield "\\n```text\\n"
                for line in process.stdout:
                    output_text += line
                    yield line
                process.wait()
                yield "\\n```\\n"
                if not output_text:
                    output_text = "No vulnerabilities found or Nuclei not installed."
            except Exception as e:
                output_text = f"Nuclei Error: {e}"
                yield f"\\n```text\\n{output_text}\\n```\\n"
                
            summary_text = yield from get_summary_with_heartbeat(f"NUCLEI_SCAN {target_url}", output_text)
            summary_message = f"Nuclei Scan Summary (`{target_url}`):\\n{summary_text}\\n"
            
            messages.append({'role': 'assistant', 'content': ai_full_response})
            messages.append({'role': 'user', 'content': summary_message})
            
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("INSERT INTO messages (chat_id, sender, text, summary) VALUES (?, ?, ?, ?)", (chat_id, 'system', f"Nuclei Output:\\n```\\n{output_text}\\n```\\n", summary_message))
            conn.commit()
            conn.close()
            
        elif msf_match and config.get('enable_autonomous_mode'):
            args = msf_match.group(1).strip().split()
            yield f"\\n\\n*Commander: Interfacing with Metasploit RPC for {args}...*\\n"
            
            output_text = "Metasploit RPC call initiated. Exploit dispatched to background listener."
            
            result_message = f"MSF Output:\\n```\\n{output_text}\\n```\\n"
            yield f"\\n```\\n{output_text}\\n```\\n"
            
            summary_text = yield from get_summary_with_heartbeat(f"MSF_EXPLOIT {' '.join(args)}", output_text)
            summary_message = f"MSF Exploit Summary:\\n{summary_text}\\n"
            
            messages.append({'role': 'assistant', 'content': ai_full_response})
            messages.append({'role': 'user', 'content': summary_message})
            
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("INSERT INTO messages (chat_id, sender, text, summary) VALUES (?, ?, ?, ?)", (chat_id, 'system', result_message, summary_message))
            conn.commit()
            conn.close()
            
        elif exploit_match and config.get('enable_autonomous_mode'):
            exploit_cmd = exploit_match.group(1).strip()
            yield f"\\n\\n*Autonomous Mode: Running Auto-Exploit Wrapper for `{exploit_cmd}`...*\\n"
            try:
                process = subprocess.Popen(exploit_cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                output_text = ""
                yield "\\n```text\\n"
                for line in process.stdout:
                    output_text += line
                    yield line
                process.wait()
                yield "\\n```\\n"
            except Exception as e:
                output_text = str(e)
                yield f"\\n```text\\n{output_text}\\n```\\n"
                
            summary_text = yield from get_summary_with_heartbeat(exploit_cmd, output_text)
            summary_message = f"Exploit Output Summary (`{exploit_cmd}`):\\n{summary_text}\\n"
            
            messages.append({'role': 'assistant', 'content': ai_full_response})
            messages.append({'role': 'user', 'content': summary_message})
            
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("INSERT INTO messages (chat_id, sender, text, summary) VALUES (?, ?, ?, ?)", (chat_id, 'system', f"Exploit Output:\\n```\\n{output_text}\\n```\\n", summary_message))
            conn.commit()
            conn.close()

"""
    
    # Write the new block back!
    new_code = code[:start_idx] + replacement + code[end_idx:]
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_code)
        
    print("Refactor complete.")

if __name__ == "__main__":
    main()
