"""Optional local voices. Exact upstream files, sizes and SHA-256 digests."""

COMMON = (
    ("https://files.pythonhosted.org/packages/e6/7f/bcc7654037a71c703a330be75a85a76b0b548c8d0edbfe092a662d268724/flatbuffers-26.12.11-py3-none-any.whl",
     30962, "d66fbef33012bcb895eed8254f91ced8c3d5ef4ed6019ae3fe96195edd53e6b3"),
    ("https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl",
     140049, "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2"),
    ("https://files.pythonhosted.org/packages/9a/70/875f4a23bfc4731703a5835487d0d2fb999031bd415e7d17c0ae615c18b7/pathvalidate-3.3.1-py3-none-any.whl",
     24305, "5263baab691f8e1af96092fa5137ee17df5bdfbd6cff1fcac4d6ef4bc2e1735f"),
)

WINDOWS = (
    ("https://files.pythonhosted.org/packages/6f/ee/a776ccc71ba54de3739c20c7c815d9695c55db1d08e2b3c621452676c23f/onnxruntime-1.32.0-cp313-cp313-win_amd64.whl",
     16697937, "c7f9aa98036ba2a47aa041a4a8c6d0a1f7bfe1bde44c131dcd15ce334f2f148d"),
    ("https://files.pythonhosted.org/packages/2e/22/61932d4cc8cd39fe970a7ede457e32babee43bbc2b0ace51e235456ddb57/piper_tts-1.9.2-cp39-abi3-win_amd64.whl",
     34802488, "0c89e953a9a8dd43fbac1137774607a6d8dc41364575c8ac743e17f5b1ff526c"),
    ("https://files.pythonhosted.org/packages/42/58/ad17a11e101083565f338e9d21aa31bff4a10a81cbfec25f3dc6153bee11/protobuf-7.37.1-cp310-abi3-win_amd64.whl",
     473735, "95e9203bdda228df098d4edee78602d00d31939189cddebd488e2c3990834cc8"),
)

LINUX = (
    ("https://files.pythonhosted.org/packages/a3/81/55845186c20cba59f614991f4065dea148e48eeb9749893768c85ce64327/onnxruntime-1.32.0-cp312-cp312-manylinux_2_28_x86_64.whl",
     27780211, "99e1074c4b2197accd5073052a465361be17b89c093b8ffb6e6bd8f986c52df8"),
    ("https://files.pythonhosted.org/packages/3d/45/fc821cfc3d380a754f7056aebbaf89d3b836130466842d29870e347c8dd3/piper_tts-1.9.2-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.manylinux_2_28_x86_64.whl",
     34809967, "d6a62533362dc536efba5a71723a53c12676466904bea0ffe0d9e731b2e212a5"),
    ("https://files.pythonhosted.org/packages/75/4d/b7a3fe939b2401acba4492e7b19881c001cc3de7a2e500147cb7832b880c/protobuf-7.37.1-cp310-abi3-manylinux2014_x86_64.whl",
     360691, "bd78ca54d30a0569dafd4230d20891906145c06a98343e83bf71b186fca81417"),
)

BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/6992629d6fdfcf57cbf19cae34e747a532a390f6/"
VOICES = {
    "thorsten": (
        (BASE + "de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx",
         63221984, "fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f"),
        (BASE + "de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx.json",
         6455, "e5bb7410dcbbcc0be6f4544f6bc66612b315ab5cb3099ec44bb46d860bc7cca9"),
    ),
    "alba": (
        (BASE + "en/en_GB/alba/medium/en_GB-alba-medium.onnx",
         63221984, "1f9da809b6da1ef4190bb5dd6cce4f4af803274539e9cf9e0693085150bac3d7"),
        (BASE + "en/en_GB/alba/medium/en_GB-alba-medium.onnx.json",
         6295, "ed4b1f015a8aae5eb26d4bdeed7b712c660f5698a0dd954aa6df9c8be60b900b"),
    ),
    "davefx": (
        (BASE + "es/es_ES/davefx/medium/es_ES-davefx-medium.onnx",
         63221984, "d2c9224e122321aac3c33343957fff4d0f465226cb74c66b0f520ca3f8c0dd07"),
        (BASE + "es/es_ES/davefx/medium/es_ES-davefx-medium.onnx.json",
         6175, "7d82d069eccca0f87963bd23c33166fe1ef6d24a6b231543931bfe692397f256"),
    ),
    "darkman": (
        (BASE + "pl/pl_PL/darkman/medium/pl_PL-darkman-medium.onnx",
         63221984, "cf757ee307e3a7c23d5d8f69934deab51683d01c1c6be376d3e13146020f1530"),
        (BASE + "pl/pl_PL/darkman/medium/pl_PL-darkman-medium.onnx.json",
         6133, "1208a7d257daba8d0a421e9f55ec8210db009d785cd4f7e0b0c9936b3168f1a0"),
    ),
    "gosia": (
        (BASE + "pl/pl_PL/gosia/medium/pl_PL-gosia-medium.onnx",
         63221984, "d322ded1f1daffeab41bbacd43d6f62ac83a4a5d4d63a297aa39f345f506b358"),
        (BASE + "pl/pl_PL/gosia/medium/pl_PL-gosia-medium.onnx.json",
         6131, "f0cc2f4f53d60274a79bf6ec9d8d17c02e188ae3c7cc170f6d308a97526c351b"),
    ),
}
