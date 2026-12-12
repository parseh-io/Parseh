#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The pins of OPUS-MT's large models as Parseh converted them for the app (a0.8.3, more translators 5.6).

One row per repository `parseh/<folder>` on Hugging Face: the directions it serves (Parseh's codes) and the
target-language token each needs (None: the model has one target language), its licence (the source model's:
Apache-2.0 for Helsinki-NLP's 2024 "tc-bible" models, CC-BY-4.0 for the others), and each file the app reads with its SHA-256 and bytes, as
converted on 2026-12-11, en->zh's on 2026-12-12 (../Parseh-translator-models/pins.json, PUBLISH.md).

`revision` is the commit of the repository: the owner uploaded all 17 on 2026-12-11, and each pin was proven from
its public address (no token) the same day; on 2026-12-12 he replaced en->zh (`opus-mt-en-zh`) by a new revision
converted from Helsinki-NLP's 2020 model, proven the same way that day -- the revision exists, the repository is public and ungated, and every
file the app fetches has the size and SHA-256 below.  The files come from Hugging Face at that revision.  A model
whose revision is empty would not be offered (lib/getopusmt.py says so in words); PARSEH_OPUSMT_FROM, a local folder
holding the files, is a development override only (building and testing without the network).
"""

# the files the app reads, in the order they are fetched (the two big ones first: a cut download resumes there)
FILES = ('encoder_model.int8.onnx', 'decoder_model_merged.int8.onnx', 'source.spm', 'target.spm', 'vocab.json', 'meta.json', 'LICENSE', 'NOTICE')

# folder -> {"revision", "licence", "directions": {direction: target token or None},
#            "files": {file: (sha256, bytes)}}
PINS = {
 'opus-mt-ar-en': {
  "revision": "32b96aa9ee5612180e2354fb99b44806086c637f", "licence": 'cc-by-4.0',
  "directions": {'ar-en': None},
  "files": {
   'encoder_model.int8.onnx': ('42ffd7a6f18f5668949895a7b3497ce285dac5d9832eef72c7c2a4625e19a7d8', 139889263),
   'decoder_model_merged.int8.onnx': ('0f1cb8660ac6cea9a4c93abb7f03156297744f97986dcb2ed9847decc49cbee1', 229024020),
   'source.spm': ('fce8e7e41d2e9337d5176edc530bd900efd6d99f86153f755c88529796b67a65', 915066),
   'target.spm': ('cd90eef39e9f181bac516565a7bfc239306ecd446eb0adc85a44be4458fe6fe9', 804240),
   'vocab.json': ('c689b18dd0b9486500d495940d0b9036d9557e9195526ca2f5098133bdaf6484', 2195976),
   'meta.json': ('7ef6297c2262f988d98f19c2d20ba630526e171cce56f74531052fcfe6a14eea', 19598),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('3a248a9f4d3d4a88d9639964a70f34dbf1d669b5615607dc9b78a00dbe4a4d98', 1062),
  }},
 'opus-mt-cat_oci_spa-en': {
  "revision": "d2fc61e016f7c76e9a22f712e3a68ce98b9c4957", "licence": 'cc-by-4.0',
  "directions": {'es-en': None},
  "files": {
   'encoder_model.int8.onnx': ('a0e484ce737337392dc050525909403f8088f7d4459d557bbc2d60a80137cf58', 133355914),
   'decoder_model_merged.int8.onnx': ('2eed53606b48d56e471907031ba636dc38e213df53484038b19e4c3ef45f4a79', 215900155),
   'source.spm': ('0a23783d3c79054e9033fa55aaaeeeb6513cf712063ea87b4eeff5014ee49134', 820182),
   'target.spm': ('e8ba58a95c4029a5c5a16c43f6784ee30fe197a1766bf2dbacc9f9b255f9361e', 802657),
   'vocab.json': ('8ca07a99593025777e3d72bac2fbc8fecc225c47c9c085c1b87cc7da7246ccd1', 1365709),
   'meta.json': ('89f1544ddaa8dbcc6500fe6960c3db72ba1f8a29ac56651eef53a7ac481105db', 19603),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('aa8e85004d6d9fef0dfd03ef07785eb2ec8ecb5adfddc7654cdb5c9fd838b255', 1088),
  }},
 'opus-mt-deu_eng_fra_por_spa-iir': {
  "revision": "577d72e2525cf04b2fa5c12012c626610d7e30ea", "licence": 'apache-2.0',
  "directions": {'en-fa': '>>fas<<'},
  "files": {
   'encoder_model.int8.onnx': ('0cbd6352a144348b6cf56011322a6044d76648d2e674486ed4e03e86148439db', 140893488),
   'decoder_model_merged.int8.onnx': ('9e3f21d55c3bef980baf40b203a0a0cdf30e60c3acb430e1a3392d221db80a62', 231037406),
   'source.spm': ('53c59218af2fc5810fc2016b81e59f0292761116929ace43d998350513d874f3', 802230),
   'target.spm': ('40c5f34005866ed800b90815e0c220112e5e3e6044eedaf37d9fa03b0e77a21b', 924635),
   'vocab.json': ('8638b70ceabde227807dd253c59debf37726c54ccca18a859461dfdada31e2a8', 2016575),
   'meta.json': ('1452269ef63aba6e50a7d334b032a6e2a07bea4b75455c429a99e5326cbf4adc', 19352),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('302ba89b5cd68d7ce1ac42c9e38ac4afbbb22c89f745491b32b5343ba9b3ef1c', 1091),
  }},
 'opus-mt-deu_eng_fra_por_spa-itc': {
  "revision": "94036e50bd2afae8e08671142e3ca0cb76b70302", "licence": 'apache-2.0',
  "directions": {'en-it': '>>ita<<', 'en-ca': '>>cat<<'},
  "files": {
   'encoder_model.int8.onnx': ('e9a03ac329065c137d2e48fd7742f98734ed48aa63ccf41f479c7ad2876e8e7e', 123852136),
   'decoder_model_merged.int8.onnx': ('ef9a90c0fd5d6b685b3affb938cc475216361aecce40366e122dae0d9fa0c43a', 196809623),
   'source.spm': ('54be9a51c39e97d551ad21e4c7fd753ef18176f36e7a4546092cc038229a86de', 806917),
   'target.spm': ('62211bb05219df8623a25ba622e64d96f33fbb0675bf44668f2b0a476af5f895', 805370),
   'vocab.json': ('8727c50665ce323f8e3e48e489f199b7e39b867e52eaac19883cb7b4ef18fb8a', 1118147),
   'meta.json': ('ac515f3dd4d87de31b51f7fe5707c334f21b79dadf6e3c40754b29e285bf45d6', 20922),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('d649ab7848da6ee1059e37c93de6f41c1de1702422fadb4196a813b4e12aba74', 1091),
  }},
 'opus-mt-en-ar': {
  "revision": "d1f49a2fb644531216cfe9c657cd16c9f4dec203", "licence": 'cc-by-4.0',
  "directions": {'en-ar': '>>ara<<'},
  "files": {
   'encoder_model.int8.onnx': ('7a1e24329e9afcdc6008bf7697dc4b70c3af36afd684ae8a658899e9d05fa986', 140030489),
   'decoder_model_merged.int8.onnx': ('5587706655d23d879af6a7ca4df018087c8c9fca93c1c433650bfc27722fba54', 229308249),
   'source.spm': ('0a9b220e324e29d4fbab530747ab82968a79d5408f1b3210f0f6d812d148b7d2', 806127),
   'target.spm': ('db09c46631638384f2b13ccdececb1c88103f0e59c14d5def247975007e7eaac', 916373),
   'vocab.json': ('960481e296cda090df4cd16f1917984ae128c3faded421927c2ad295fdf5dd69', 2205111),
   'meta.json': ('029cdd1beaeb716644c9fa60499766c1f131814ca051a4ec9d95f0ea45b63743', 19647),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('8ce6f45ec9693ca730b5f09ba5caa4ae9faeba2cc7749adcb23fe7e24ae42afe', 1062),
  }},
 'opus-mt-en-de': {
  "revision": "57ac5c4bdb67a531f10803c97a4388c87d9d0565", "licence": 'cc-by-4.0',
  "directions": {'en-de': None},
  "files": {
   'encoder_model.int8.onnx': ('df8781c074dcf62e4eaf5ca0ed12c725cdedf08b9eb9be6ef799bf0d08b9bd41', 143874477),
   'decoder_model_merged.int8.onnx': ('b83dd3a73092b84e8341f7be5074776a6d5023d1c4401599eab07020b2c3a5c9', 237028317),
   'source.spm': ('209a2bf269540755fc2a29491e57c963bc8c6c1d14dab9f0779cf1dc54fc7d8c', 794463),
   'target.spm': ('44faa3234c2e663705f548e868d84d204530af95812b24f320a6d9ace9ae6482', 818726),
   'vocab.json': ('48965870075904f08e6ad5a2b32874c3dcf3f9b72b089e75ea81d1425516c007', 1697908),
   'meta.json': ('d8f009310b4db55e8c4c51c257c2d267ece852393abde20e055b027c2b391486', 19873),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('54cc4966905dd22da3bd72bcbb3edcf37bc3fe8715df7fae4b27b922f5093aaa', 1070),
  }},
 'opus-mt-en-es': {
  "revision": "1c096473d890164ceec47dddae4674801f5665c4", "licence": 'cc-by-4.0',
  "directions": {'en-es': None},
  "files": {
   'encoder_model.int8.onnx': ('a41636c94f60e3eff740a7735f832bb977198744957a634bf9098bb17cd1f664', 133661294),
   'decoder_model_merged.int8.onnx': ('678a66542557fcc7eaac7042f4d89d658d87300e2a4649379f26dd7072379459', 216505490),
   'source.spm': ('b1763341d3a71262ed5aacc3f8287d3c3c2f2ae82295e11d03aea80879c98009', 804235),
   'target.spm': ('c70086dcac73d9c759cca0b5f195a073033906dcd29433d6c5fe74e66b2cc8da', 824118),
   'vocab.json': ('ee2728c5deb7c2dbe255df52b02b45285fda8a7c4dafc236e6d2af5dbeab5a36', 1378022),
   'meta.json': ('2e42c956c94cf06ac109f627ef84dc140a43b5fe700458ccda80b22c968da4e3', 19610),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('c48d645959067901718cb2a083b73dac1c805c213db835c17bc700c150073f06', 1062),
  }},
 'opus-mt-en-fr': {
  "revision": "460f072552c5bc7637ac6c74b5ffb8393afe8108", "licence": 'cc-by-4.0',
  "directions": {'en-fr': None},
  "files": {
   'encoder_model.int8.onnx': ('80d29b86b5dd4859f42f8a73f8da7ac5cb123b270b41fd92f00a5aefa5145068', 131602943),
   'decoder_model_merged.int8.onnx': ('09f2584b20ef550fe94fa088fbc4fbd53a0590a8426af99291dd48fe94e8e4d5', 212377730),
   'source.spm': ('18bb5a422a53a0bd699b005c8086cbd58a85c4be427fd57ca687c958588edcc9', 802408),
   'target.spm': ('6437b5600d2ae14888939e589773b09bc667c77e81326e20e3f57698a4078593', 819955),
   'vocab.json': ('2994b7def69d6495d8f02369b57e3f04e2474f76ce64eda2921643e1f76fef41', 1332010),
   'meta.json': ('f0f10ad36e04e401251193ae3a632526a235cdd34a334a00bbbaf11d2a585bdf', 19601),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('78206a7c3c0f6fabd08b51324b5d28f7f94ba44543507bf9b0ac8781bfab9a4e', 1062),
  }},
 'opus-mt-en-tr': {
  "revision": "d167401ccacadfe1dc1aecd8f491784e1ac679da", "licence": 'cc-by-4.0',
  "directions": {'en-tr': None},
  "files": {
   'encoder_model.int8.onnx': ('26e689dd9fb50f6d5605f518465915c3960b6bbd981227ff7e3203cb738beb1e', 135743127),
   'decoder_model_merged.int8.onnx': ('ef66fc752b6fc5ce8a88c7e10b148fb9465cfce4722fed21945c1564b282fc82', 220691518),
   'source.spm': ('180d3f94ddfee5585d78b702290ded0f4f9bd40f299349c8383b32a579fefad4', 796953),
   'target.spm': ('cd0c475692178b6c626aadaef01bd8f98d8053946938e4e67005fc1e4811d797', 833391),
   'vocab.json': ('01ef522455d2bf22b0716416ee34688cc2b3f5fa257f742665d21b6acc450ac1', 1501287),
   'meta.json': ('852c63221adc5dd7bb4d2c80dff6a270bd9ba2af1493b7f387a3fa6a60260239', 19589),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('fcc49044f302c3dddcff0deb89cf640809a5e59ceb0c3a54ef0c377334893839', 1062),
  }},
 'opus-mt-en-zh': {
  "revision": "ee03dd8092eb8aedd8c31567cb6ad606aaf0ee09", "licence": 'cc-by-4.0',
  "directions": {'en-zh': '>>cmn_Hans<<'},
  "files": {
   'encoder_model.int8.onnx': ('b7ccc711b59cd3e88427831e5d7b88eb1aaf2afd9c31664f97daf9bbba860194', 52873876),
   'decoder_model_merged.int8.onnx': ('bec16d13066218d9e051b498a57aec00765d4fb7f6c594044032ec4d1e84ea01', 93744979),
   'source.spm': ('5775ddc9e3ff2fae91554da56468ad35ff56edaba870fea74447bc7234bfdaa8', 806435),
   'target.spm': ('81dc94efa84e4025ef38d25d5d07429fe41e3eb29d44003f1db6fe98487b0052', 804600),
   'vocab.json': ('f1832ca38f7aa158b9a944ff583e4901e6b37d9d4ad9241f03838e636e9cfb03', 1617791),
   'meta.json': ('5844ab3b5299f0f3c5624f5fadf64f6f54cee935d1b97ca093f183a6a97106db', 18706),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('7ea4d7472ff330ad142bca5613b88f04d14913ee20e3239f6d90c93946756ba9', 1025),
  }},
 'opus-mt-gmw-en': {
  "revision": "7354af3b94844caf10ce2e6c4f344631856f0612", "licence": 'apache-2.0',
  "directions": {'de-en': None},
  "files": {
   'encoder_model.int8.onnx': ('4cf5fa63dc2b10ff94a5b35d9320d54338152fd777c2061741c7a2adf3c1226c', 133328325),
   'decoder_model_merged.int8.onnx': ('68519a40f87c686e1e7e25eca85b9cc84f73829abbae2fc9e03a2a270691e51b', 215852366),
   'source.spm': ('3316b51584d8dbea9d6f82d2981dee728c758edfcc96298c1df8afc383ff7ed8', 795564),
   'target.spm': ('4a63223a0526df5a86520746b752c6a95a73d513e860715d18169cdb294ee726', 795314),
   'vocab.json': ('857ff1e374d58204b572cd362cb32953fcb69da0fa9b086e92c479d3c148975e', 1336397),
   'meta.json': ('a352ac1ba389bc42993028373a20436496cfacd3287e82e632ce07f516123bcb', 19216),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('9306db2aff7572170fc4216b3b05c30a1e81e13e9f28a8363d971878566ddc72', 1041),
  }},
 'opus-mt-inc-en': {
  "revision": "d09a232eb100cd2074e163692b29afe27d25433d", "licence": 'apache-2.0',
  "directions": {'hi-en': None},
  "files": {
   'encoder_model.int8.onnx': ('19aa41c63a34ef750763e0a21d9a659af229561a5fc9267c718ee96732c9f68d', 140827990),
   'decoder_model_merged.int8.onnx': ('81ff955ce3cbdb65a32439de4ae82b9f3551aa3ac1b0cf37526590956c5821a7', 230922314),
   'source.spm': ('064f269ca20cddbefd4e62905ced665eb21b8bd078ccadae0554aa2c96985f26', 985685),
   'target.spm': ('b291fbf44ab0a7da46c8d188349c2dbee760bd6b0ecf8e0cea31e6ca831b4de6', 802433),
   'vocab.json': ('e642dba48b364c8d6b872e04c4c7bdc2bc07888f238d1c3af02c4a265752e5bb', 2071979),
   'meta.json': ('5686f902208c9e27c34886acaf43de667d3be9b9710c61350a0aa268c72b1647', 19336),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('03f14f52d527ab5ced4e74f960466edf8441ea06fa802d1931b657a087cfa6ae', 1041),
  }},
 'opus-mt-ira-deu_eng_fra_por_spa': {
  "revision": "062d1c2bd56929c86a348b93e8f6a635e0beeade", "licence": 'apache-2.0',
  "directions": {'fa-en': '>>eng<<'},
  "files": {
   'encoder_model.int8.onnx': ('0968226f3f907ace326a1191f247b632c8a031fc2a59e4e0aca719760a085384', 139732307),
   'decoder_model_merged.int8.onnx': ('e7cc3fe6f504154aab95ceaaba1a920dabd217fbfced4b0ec26df42c383b69c3', 228723274),
   'source.spm': ('467f88a72be71e523bca01c4ffd970d3466ff3d405b91c6e12f607570ed06dba', 885588),
   'target.spm': ('ac3b523a6d0e93e46954b126e38bc2fbb9dd285fb312c3fdc8b319fddc3d299a', 803985),
   'vocab.json': ('3fa752fca8c4f28a4379396108cd1a954b210d8ff196ebd1618b0bb45a2af83b', 2096597),
   'meta.json': ('2903ac97b4cb49219dc62b311c39bf88ad5b57f9536af8db0168ecfd59728d7b', 19336),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('da989a50665f43302f1f265bd985404bc4f80921137b4e8f201a70f89f57421c', 1091),
  }},
 'opus-mt-roa-en': {
  "revision": "e54182be71d3fda7191e265b8d4b641b4317939a", "licence": 'apache-2.0',
  "directions": {'fr-en': None, 'it-en': None, 'ca-en': None},
  "files": {
   'encoder_model.int8.onnx': ('289e5ad5c88f6bed7b6aaf068113680782dca5585a791014e3267cfa9da5c40d', 134168915),
   'decoder_model_merged.int8.onnx': ('1cd60421d6be87349fda6a5399bceb9da17f622eb0a731094da898f4b0ae1749', 217539842),
   'source.spm': ('adda68b5bfa9a3dd63794193af5423933eb86896aa2be1f4f8a750994dbee140', 808605),
   'target.spm': ('c3ce42eb9d1ca0b2c7926be6b80e3391a86ed2d8291e0982cc2509f65f8d2953', 799586),
   'vocab.json': ('73a3f6c2d9de47e128ae1109ad39a7657e5e316e77308e5ecad3374015bd6b80', 1370666),
   'meta.json': ('654a38bf6b3ca7ea23729410261e300c2e42dc0dea9e3b10d125af5a8c03c5e1', 22024),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('1714fdaa0f8c94b94255a0c7d4db38343d356ae100e4d21ca51a88e550d1b6a5', 1041),
  }},
 'opus-mt-tr-en': {
  "revision": "40af50cf853c1c97fe4caaa69d1fd1fc1cc160e0", "licence": 'cc-by-4.0',
  "directions": {'tr-en': None},
  "files": {
   'encoder_model.int8.onnx': ('ed7823d1b963f0dc35c7fc683e985420ee85368127d14e7a4855d08f4ebc7cbc', 135742936),
   'decoder_model_merged.int8.onnx': ('7c3f5663d4c2b1ede777c1734c1519a26349bb5079fdf1ce36e329917e162cd8', 220691351),
   'source.spm': ('a6946a00a5cbd04044bb1c25b48ea798561a2fd12d872e5d1452bdc3dc076e77', 833378),
   'target.spm': ('cfd9506b675c3f26850ae08995f5a7c8baf56db49d9784a80f418fb8a9210d48', 796940),
   'vocab.json': ('01ef522455d2bf22b0716416ee34688cc2b3f5fa257f742665d21b6acc450ac1', 1501287),
   'meta.json': ('550612c5dc501d9b902eab80ae29ca84fb7fb0a054ebf28cc2892a634d140f2b', 19560),
   'LICENSE': ('d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744', 17023),
   'NOTICE': ('202fda2d643120b95d978e54486cec76d11c4790fed3e0ed21492e848528ef40', 1062),
  }},
 'opus-mt-zhx-en': {
  "revision": "5922a3271e62264ae778624836f0fefb9e52df18", "licence": 'apache-2.0',
  "directions": {'zh-en': None},
  "files": {
   'encoder_model.int8.onnx': ('09bcaae12bafe433df8d58f380dc7179a4570dae1c9c7e1b277859fbb0a13e30', 137311738),
   'decoder_model_merged.int8.onnx': ('b6351241a64274f7d7a0483799c6062d910316c5ceb5d0887db70930d7be15d0', 223854551),
   'source.spm': ('313c9902436e4f7670536d9b21513165aae91f458d2acdf6394eb8fd051cb68a', 722514),
   'target.spm': ('083dcaab8b4fb7f3df49c660dc886427530e3b2f608e8f543396bbb83526a0dd', 781739),
   'vocab.json': ('cf38727acf2124fc1d6b51016a192b38c532e0b0550bdcb0cc1ac4187cffc368', 1419021),
   'meta.json': ('7a6a0ab0d99a5ae2106b463f412cfc61cbff47e9c560cab302ffbd46e47f7640', 19199),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('92e7b3bb7ca55e29090a2214882cd4315b2316466c76187dcc5925ae98a9dca1', 1041),
  }},
 'opus-mt-deu_eng_fra_por_spa-inc': {
  "revision": "c78910eee0558b2b8bda838a8d5d46b0828f6db0", "licence": 'apache-2.0',
  "directions": {'en-hi': '>>hin<<'},
  "files": {
   'encoder_model.int8.onnx': ('33ecbe37b5b406bcecb4eb34e44c0d13f327b3665e6aad1228f9635fa64aaca0', 140705363),
   'decoder_model_merged.int8.onnx': ('64330b1175e4cd9c0794ccb90654b176600326507ad82ec3a514cd93c4014166', 230666302),
   'source.spm': ('beeeadf98e7c1cfb3609db2af734a2aad332091428d2c7d6d875073b31fdfd95', 802420),
   'target.spm': ('6c7d11c29930951f01ab91b858356808d171afc5cb276211349c2706b09c576b', 967595),
   'vocab.json': ('4061e9d94fe5e8b7d88fb756c5d50585f12b6a195ac9085ee34727c6c5462592', 2041557),
   'meta.json': ('9a79652aa383d22d6e3f3242ee3e1f8482b78ab0cc931dfae583d8f63a9df42e', 19444),
   'LICENSE': ('cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30', 11358),
   'NOTICE': ('4fb21789bb18ccf92868585473664ab20f36479239d39649efd21d01a652d470', 1091),
  }},
}
