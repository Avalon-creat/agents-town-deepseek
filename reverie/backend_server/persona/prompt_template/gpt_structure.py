"""
Author: Joon Sung Park (joonspk@stanford.edu)

File: gpt_structure.py
Description: Wrapper functions for calling OpenAI APIs.
"""
import json
import random
import openai
import time

from utils import *

openai.api_key = openai_api_key

# API请求超时时间（秒）
API_TIMEOUT = 120
# API请求最大重试次数
API_MAX_RETRIES = 3
# 重试间隔（秒）
API_RETRY_DELAY = 5

def temp_sleep(seconds=0.1):
  time.sleep(seconds)

def ChatGPT_single_request(prompt):
  temp_sleep()

  for attempt in range(API_MAX_RETRIES):
    try:
      completion = openai.ChatCompletion.create(
        model="deepseek-chat",
        messages=[{"role": "user", "content": prompt}],
        request_timeout=API_TIMEOUT
      )
      return completion["choices"][0]["message"]["content"]
    except openai.error.Timeout:
      print(f"[API超时] ChatGPT_single_request 第{attempt+1}次重试...")
      time.sleep(API_RETRY_DELAY)
    except openai.error.RateLimitError:
      print(f"[API限流] 等待{API_RETRY_DELAY*2}秒后重试...")
      time.sleep(API_RETRY_DELAY * 2)
    except Exception as e:
      print(f"[API错误] {type(e).__name__}: {e}")
      if attempt < API_MAX_RETRIES - 1:
        time.sleep(API_RETRY_DELAY)
  print("[API] ChatGPT_single_request 所有重试失败")
  return "ChatGPT ERROR"


# ============================================================================
# #####################[SECTION 1: CHATGPT-3 STRUCTURE] ######################
# ============================================================================

def GPT4_request(prompt):
  temp_sleep()

  for attempt in range(API_MAX_RETRIES):
    try:
      completion = openai.ChatCompletion.create(
        model="gpt-4",
        messages=[{"role": "user", "content": prompt}],
        request_timeout=API_TIMEOUT
      )
      return completion["choices"][0]["message"]["content"]
    except openai.error.Timeout:
      print(f"[API超时] GPT4_request 第{attempt+1}次重试...")
      time.sleep(API_RETRY_DELAY)
    except Exception as e:
      print(f"[API错误] {type(e).__name__}: {e}")
      if attempt < API_MAX_RETRIES - 1:
        time.sleep(API_RETRY_DELAY)
  print("[API] GPT4_request 所有重试失败")
  return "ChatGPT ERROR"


def ChatGPT_request(prompt, max_tokens=256):
  # temp_sleep()
  for attempt in range(API_MAX_RETRIES):
    try:
      completion = openai.ChatCompletion.create(
        model="deepseek-chat",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        request_timeout=API_TIMEOUT
      )
      return completion["choices"][0]["message"]["content"]
    except openai.error.Timeout:
      print(f"[API超时] ChatGPT_request 第{attempt+1}次重试...")
      time.sleep(API_RETRY_DELAY)
    except openai.error.RateLimitError:
      print(f"[API限流] 等待{API_RETRY_DELAY*2}秒后重试...")
      time.sleep(API_RETRY_DELAY * 2)
    except Exception as e:
      print(f"[API错误] {type(e).__name__}: {e}")
      if attempt < API_MAX_RETRIES - 1:
        time.sleep(API_RETRY_DELAY)
  print("[API] ChatGPT_request 所有重试失败")
  return "ChatGPT ERROR"


def GPT4_safe_generate_response(prompt, 
                                   example_output,
                                   special_instruction,
                                   repeat=3,
                                   fail_safe_response="error",
                                   func_validate=None,
                                   func_clean_up=None,
                                   verbose=False): 
  prompt = 'GPT-3 Prompt:\n"""\n' + prompt + '\n"""\n'
  prompt += f"Output the response to the prompt above in json. {special_instruction}\n"
  prompt += "Example output json:\n"
  prompt += '{"output": "' + str(example_output) + '"}'

  if verbose: 
    print ("CHAT GPT PROMPT")
    print (prompt)

  for i in range(repeat): 

    try: 
      curr_gpt_response = GPT4_request(prompt).strip()
      end_index = curr_gpt_response.rfind('}') + 1
      curr_gpt_response = curr_gpt_response[:end_index]
      curr_gpt_response = json.loads(curr_gpt_response)["output"]
      
      if func_validate(curr_gpt_response, prompt=prompt): 
        return func_clean_up(curr_gpt_response, prompt=prompt)
      
      if verbose: 
        print ("---- repeat count: \n", i, curr_gpt_response)
        print (curr_gpt_response)
        print ("~~~~")

    except: 
      pass

  return fail_safe_response


def ChatGPT_safe_generate_response(prompt, 
                                   example_output,
                                   special_instruction,
                                   repeat=3,
                                   fail_safe_response="error",
                                   func_validate=None,
                                   func_clean_up=None,
                                   verbose=False,
                                   ): 
  # prompt = 'GPT-3 Prompt:\n"""\n' + prompt + '\n"""\n'
  prompt = '"""\n' + prompt + '\n"""\n'
  prompt += f"将上述提示的响应输出为json格式。{special_instruction}\n"
  prompt += "示例输出json:\n"
  prompt += '{"output": "' + str(example_output) + '"}'

  if verbose: 
    print ("CHAT GPT PROMPT")
    print (prompt)

  for i in range(repeat): 

    try: 
      curr_gpt_response = ChatGPT_request(prompt).strip()
      end_index = curr_gpt_response.rfind('}') + 1
      curr_gpt_response = curr_gpt_response[:end_index]
      curr_gpt_response = json.loads(curr_gpt_response)["output"]

      # print ("---ashdfaf")
      # print (curr_gpt_response)
      # print ("000asdfhia")
      
      if func_validate(curr_gpt_response, prompt=prompt): 
        return func_clean_up(curr_gpt_response, prompt=prompt)
      
      if verbose: 
        print ("---- repeat count: \n", i, curr_gpt_response)
        print (curr_gpt_response)
        print ("~~~~")

    except: 
      pass

  return fail_safe_response


def ChatGPT_safe_generate_response_OLD(prompt, 
                                   repeat=3,
                                   fail_safe_response="error",
                                   func_validate=None,
                                   func_clean_up=None,
                                   verbose=False): 
  if verbose: 
    print ("CHAT GPT PROMPT")
    print (prompt)

  for i in range(repeat): 
    try: 
      curr_gpt_response = ChatGPT_request(prompt).strip()
      if func_validate(curr_gpt_response, prompt=prompt): 
        return func_clean_up(curr_gpt_response, prompt=prompt)
      if verbose: 
        print (f"---- repeat count: {i}")
        print (curr_gpt_response)
        print ("~~~~")

    except: 
      pass
  print ("FAIL SAFE TRIGGERED") 
  return fail_safe_response


# ============================================================================
# ###################[SECTION 2: ORIGINAL GPT-3 STRUCTURE] ###################
# ============================================================================

def GPT_request(prompt, gpt_parameter):
  temp_sleep()
  for attempt in range(API_MAX_RETRIES):
    try:
      response = openai.Completion.create(
                  model=gpt_parameter["engine"],
                  prompt=prompt,
                  temperature=gpt_parameter["temperature"],
                  max_tokens=gpt_parameter["max_tokens"],
                  top_p=gpt_parameter["top_p"],
                  frequency_penalty=gpt_parameter["frequency_penalty"],
                  presence_penalty=gpt_parameter["presence_penalty"],
                  stream=gpt_parameter["stream"],
                  stop=gpt_parameter["stop"],
                  request_timeout=API_TIMEOUT)
      return response.choices[0].text
    except openai.error.Timeout:
      print(f"[API超时] GPT_request 第{attempt+1}次重试...")
      time.sleep(API_RETRY_DELAY)
    except Exception as e:
      print(f"[API错误] {type(e).__name__}: {e}")
      if attempt < API_MAX_RETRIES - 1:
        time.sleep(API_RETRY_DELAY)
  print("[API] GPT_request 所有重试失败")
  return "TOKEN LIMIT EXCEEDED"


def generate_prompt(curr_input, prompt_lib_file): 
  """
  Takes in the current input (e.g. comment that you want to classifiy) and 
  the path to a prompt file. The prompt file contains the raw str prompt that
  will be used, which contains the following substr: !<INPUT>! -- this 
  function replaces this substr with the actual curr_input to produce the 
  final promopt that will be sent to the GPT3 server. 
  ARGS:
    curr_input: the input we want to feed in (IF THERE ARE MORE THAN ONE
                INPUT, THIS CAN BE A LIST.)
    prompt_lib_file: the path to the promopt file. 
  RETURNS: 
    a str prompt that will be sent to OpenAI's GPT server.  
  """
  if type(curr_input) == type("string"): 
    curr_input = [curr_input]
  curr_input = [str(i) for i in curr_input]

  f = open(prompt_lib_file, "r", encoding='utf-8')
  prompt = f.read()
  f.close()
  for count, i in enumerate(curr_input):   
    prompt = prompt.replace(f"!<INPUT {count}>!", i)
  if "<commentblockmarker>###</commentblockmarker>" in prompt: 
    prompt = prompt.split("<commentblockmarker>###</commentblockmarker>")[1]
  return prompt.strip()


def safe_generate_response(prompt, 
                           gpt_parameter,
                           repeat=5,
                           fail_safe_response="error",
                           func_validate=None,
                           func_clean_up=None,
                           verbose=False): 
  if verbose: 
    print (prompt)

  for i in range(repeat): 
    # curr_gpt_response = GPT_request(prompt, gpt_parameter)
    curr_gpt_response = ChatGPT_request(prompt, gpt_parameter["max_tokens"])
    # print(curr_gpt_response)
    if func_validate(curr_gpt_response, prompt=prompt): 
      return func_clean_up(curr_gpt_response, prompt=prompt)
    if verbose: 
      print ("---- repeat count: ", i, curr_gpt_response)
      print (curr_gpt_response)
      print ("~~~~")
  return fail_safe_response


_local_embedder = None

def _get_local_embedder():
  """本地中文向量模型，替代 OpenAI ada-002（DeepSeek 无 embedding API）。"""
  global _local_embedder
  if _local_embedder is None:
    from sentence_transformers import SentenceTransformer
    _local_embedder = SentenceTransformer('shibing624/text2vec-base-chinese')
  return _local_embedder


def get_embedding(text, model="text-embedding-ada-002"):
  text = text.replace("\n", " ")
  if not text:
    text = "这是空白的"
  return _get_local_embedder().encode(text).tolist()


if __name__ == '__main__':
  gpt_parameter = {"engine": "text-davinci-003", "max_tokens": 50, 
                   "temperature": 0, "top_p": 1, "stream": False,
                   "frequency_penalty": 0, "presence_penalty": 0, 
                   "stop": ['"']}
  curr_input = ["driving to a friend's house"]
  prompt_lib_file = "prompt_template/test_prompt_July5.txt"
  prompt = generate_prompt(curr_input, prompt_lib_file)

  def __func_validate(gpt_response): 
    if len(gpt_response.strip()) <= 1:
      return False
    if len(gpt_response.strip().split(" ")) > 1: 
      return False
    return True
  def __func_clean_up(gpt_response):
    cleaned_response = gpt_response.strip()
    return cleaned_response

  # output = ChatGPT_safe_generate_response(prompt)
  output = safe_generate_response(prompt, 
                                 gpt_parameter,
                                 5,
                                 "rest",
                                 __func_validate,
                                 __func_clean_up,
                                 True)

  print (output)




















