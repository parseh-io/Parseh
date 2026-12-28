# SPDX-License-Identifier: GPL-3.0-or-later
"""The ready-made files of the program a language model runs in, checked 2026-12-28 (a0.8.8).  Data only:
lib/llamaruntime.py fetches by these and docs/glossing.md ("The writing model") says what was verified.

Two addresses and no other: llama-cpp-python's own releases on GitHub (allowed by the owner, 2026-12-28), and PyPI for the
packages it needs.  Every file by name, address, size and SHA-256, for Python 3.12.

0.3.35 is the version Parseh was measured with.  An Apple-chip Mac gets 0.3.38: the 0.3.35 file published for it is damaged
(50 of its 101 files cannot be unpacked, though its SHA-256 is the one GitHub names).
What the files ask of a computer, read from the files themselves: x86-64, a processor with AVX2, FMA, F16C and BMI2 (no
AVX-512); Linux, glibc 2.17; a Mac, macOS 11; Windows, Microsoft's C++ runtime (WINDOWS_DLLS).  Only Linux x86-64 was run.
"""

RUNTIME_PYTHON = "3.12"
GLIBC = (2, 17)
MACOS_FLOOR = 11
WINDOWS_DLLS = ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "vcomp140.dll")
# the page a person opens where Windows lacks them; Parseh itself fetches nothing from it
WINDOWS_PAGE = "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist"

PROJECT = "https://github.com/abetlen/llama-cpp-python"
CREDIT = "Andrei Betlen (llama-cpp-python); the ggml authors (llama.cpp, inside it)"
LICENCE = "MIT"

# {kind of computer (getsentmodel.platform_key): ((file, address, bytes, SHA-256), ...)}, the program itself first
WHEELS = {
    'linux x86_64': (
        ('llama_cpp_python-0.3.35-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl',
         'https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.35/llama_cpp_python-0.3.35-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl',
         23912624, 'd172f3d3c8cdd194c3c47c71cb077ed6e61354a2d0f939ceeac0c8fd29999596'),
        ('numpy-2.2.6-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl',
         'https://files.pythonhosted.org/packages/8c/3d/1e1db36cfd41f895d266b103df00ca5b3cbe965184df824dec5c08c6b803/numpy-2.2.6-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl',
         16527618, 'fd83c01228a688733f1ded5201c678f0c53ecc1006ffbc404db9f7a899ac6249'),
        ('markupsafe-3.0.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl',
         'https://files.pythonhosted.org/packages/4f/a7/aeedb5140afa41fc74c225e9184ab96723a6e873b6ee1c9fede7283456d8/markupsafe-3.0.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl',
         22985, '8e124f974786f831d6043728e38296969d3579db8896fe004682f5758e613581'),
        ('jinja2-3.1.6-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/62/a1/3d680cbfd5f4b8f15abc1d571870c5fc3e594bb582bc3b64ea099db13e56/jinja2-3.1.6-py3-none-any.whl',
         134899, '85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67'),
        ('diskcache-5.6.4-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/15/5f/95d2929ca0075b9f0a58661e2b5c3e3eb2f57a934073538655b9dafae726/diskcache-5.6.4-py3-none-any.whl',
         45631, 'b7e1a5b62f7a3846abce2e809251c681af45e53f6b1f2ef30d354026cdafb622'),
        ('typing_extensions-4.16.0-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl',
         45571, '481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8'),
    ),
    'linux aarch64': (
        ('llama_cpp_python-0.3.35-py3-none-manylinux2014_aarch64.manylinux_2_17_aarch64.whl',
         'https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.35/llama_cpp_python-0.3.35-py3-none-manylinux2014_aarch64.manylinux_2_17_aarch64.whl',
         22229259, 'b5a4abd4d1d506d6f06b997c21d0532670a3f5350c9e6cfb3e54c33bf1322584'),
        ('numpy-2.2.6-cp312-cp312-manylinux_2_17_aarch64.manylinux2014_aarch64.whl',
         'https://files.pythonhosted.org/packages/f8/35/8c80729f1ff76b3921d5c9487c7ac3de9b2a103b1cd05e905b3090513510/numpy-2.2.6-cp312-cp312-manylinux_2_17_aarch64.manylinux2014_aarch64.whl',
         14018462, 'f2618db89be1b4e05f7a1a847a9c1c0abd63e63a1607d892dd54668dd92faf87'),
        ('markupsafe-3.0.4-cp312-cp312-manylinux2014_aarch64.manylinux_2_17_aarch64.manylinux_2_28_aarch64.whl',
         'https://files.pythonhosted.org/packages/0d/f2/8f18e0b806eb13c1f8d07d917a720831ead54253a6dec011fbc78098a6f8/markupsafe-3.0.4-cp312-cp312-manylinux2014_aarch64.manylinux_2_17_aarch64.manylinux_2_28_aarch64.whl',
         24363, '6a45c3d514f2436064db00d7fc8778d888f0236ebfed649b53d13a59e69ad51b'),
        ('jinja2-3.1.6-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/62/a1/3d680cbfd5f4b8f15abc1d571870c5fc3e594bb582bc3b64ea099db13e56/jinja2-3.1.6-py3-none-any.whl',
         134899, '85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67'),
        ('diskcache-5.6.4-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/15/5f/95d2929ca0075b9f0a58661e2b5c3e3eb2f57a934073538655b9dafae726/diskcache-5.6.4-py3-none-any.whl',
         45631, 'b7e1a5b62f7a3846abce2e809251c681af45e53f6b1f2ef30d354026cdafb622'),
        ('typing_extensions-4.16.0-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl',
         45571, '481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8'),
    ),
    'windows amd64': (
        ('llama_cpp_python-0.3.35-py3-none-win_amd64.whl',
         'https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.35/llama_cpp_python-0.3.35-py3-none-win_amd64.whl',
         7086788, '31590ea000d5aff6f05f1e428048e72318a83709288159a5bd4dabec530080bb'),
        ('numpy-2.2.6-cp312-cp312-win_amd64.whl',
         'https://files.pythonhosted.org/packages/36/fa/8c9210162ca1b88529ab76b41ba02d433fd54fecaf6feb70ef9f124683f1/numpy-2.2.6-cp312-cp312-win_amd64.whl',
         12614190, 'c1f9540be57940698ed329904db803cf7a402f3fc200bfe599334c9bd84a40b2'),
        ('markupsafe-3.0.4-cp312-cp312-win_amd64.whl',
         'https://files.pythonhosted.org/packages/3f/bf/62495e180b7000aaf30000fff849e933f74264638057176cf46852500adc/markupsafe-3.0.4-cp312-cp312-win_amd64.whl',
         14303, '11935df9bf455ed0c04eb87bcd720f02b1fe5e02128a9430f23aed6f93336fc7'),
        ('jinja2-3.1.6-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/62/a1/3d680cbfd5f4b8f15abc1d571870c5fc3e594bb582bc3b64ea099db13e56/jinja2-3.1.6-py3-none-any.whl',
         134899, '85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67'),
        ('diskcache-5.6.4-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/15/5f/95d2929ca0075b9f0a58661e2b5c3e3eb2f57a934073538655b9dafae726/diskcache-5.6.4-py3-none-any.whl',
         45631, 'b7e1a5b62f7a3846abce2e809251c681af45e53f6b1f2ef30d354026cdafb622'),
        ('typing_extensions-4.16.0-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl',
         45571, '481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8'),
    ),
    'macOS arm64': (
        ('llama_cpp_python-0.3.38-py3-none-macosx_11_0_arm64.whl',
         'https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.38/llama_cpp_python-0.3.38-py3-none-macosx_11_0_arm64.whl',
         29495378, '1b239fcfd73288435d09f30a1c46488132cfa65a14c0d3fb71dc51daf355e197'),
        ('numpy-2.2.6-cp312-cp312-macosx_11_0_arm64.whl',
         'https://files.pythonhosted.org/packages/66/ee/560deadcdde6c2f90200450d5938f63a34b37e27ebff162810f716f6a230/numpy-2.2.6-cp312-cp312-macosx_11_0_arm64.whl',
         14119362, 'de749064336d37e340f640b05f24e9e3dd678c57318c7289d222a8a2f543e90c'),
        ('markupsafe-3.0.4-cp312-cp312-macosx_11_0_arm64.whl',
         'https://files.pythonhosted.org/packages/a2/f0/d6613774d86fbf6d145751d43c59875e47a6f9f17daee0aef173bd36d90e/markupsafe-3.0.4-cp312-cp312-macosx_11_0_arm64.whl',
         12050, '0930db9bdc62d22944e10b066448bb65dc9abe9112880c7cab8da54db4284d5f'),
        ('jinja2-3.1.6-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/62/a1/3d680cbfd5f4b8f15abc1d571870c5fc3e594bb582bc3b64ea099db13e56/jinja2-3.1.6-py3-none-any.whl',
         134899, '85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67'),
        ('diskcache-5.6.4-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/15/5f/95d2929ca0075b9f0a58661e2b5c3e3eb2f57a934073538655b9dafae726/diskcache-5.6.4-py3-none-any.whl',
         45631, 'b7e1a5b62f7a3846abce2e809251c681af45e53f6b1f2ef30d354026cdafb622'),
        ('typing_extensions-4.16.0-py3-none-any.whl',
         'https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl',
         45571, '481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8'),
    ),
}
