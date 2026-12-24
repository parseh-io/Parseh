#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""quickmt: translation models of one direction each, run by CTranslate2 on this computer (a0.8.3).

A PROVIDER of lib/translators.py (its docstring is the contract).  Everything Parseh knows of quickmt is here,
in its licence entry and in the guide's page about it; the rest of Parseh asks the registry.

WHAT IT IS.  The quickmt project publishes translation models made with eole and exported to CTranslate2, one
for each direction, on Hugging Face as quickmt/quickmt-<a>-<b>: about 400 MB each (16-bit weights), with a
SentencePiece model for each side.  Of Parseh's languages it has ten, with English both ways: Persian, Arabic,
Japanese, Chinese, Hindi, Turkish, German, Spanish, French and Italian.  It has NO CATALAN, and no direction
without English.  They are sentence models: the seam cuts a text into sentences before them (`sentences`).

HOW THEY RUN.  In the program the speech program is (lib/ct2translate.py, lib/getstt.py): a child process
that holds one model at a time.  quickmt's own library (github.com/quickmt/quickmt, quickmt/translator.py) reads
a sentence as its source SentencePiece's pieces and "</s>", and joins the answer's pieces with the target's
SentencePiece; lib/ct2worker.py does the same ("pieces"), so CTranslate2 and SentencePiece are all it needs.

THE FILES, PINNED: each direction's repository at a COMMIT, and the size and SHA-256 of every file a model
folder needs -- the CTranslate2 model and its vocabularies and the SentencePiece models; the repository's
eole-model/ folder (the model before its export) is never fetched.  Read from Hugging Face's own listing of
each repository on 2026-12-11 (its API, ?blobs=true: the LFS files' SHA-256; the small files fetched at the
commit and hashed).  English to French has one SentencePiece model for both sides (joint.spm.model) and one
vocabulary (shared_vocabulary.json).  Folder: mt/quickmt/<a>-<b>/.

LICENCE.  The models: CC-BY-4.0, not gated (each repository's card).  CTranslate2: MIT.
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ct2translate                                           # noqa: E402
import languages                                              # noqa: E402

REPO = "quickmt/quickmt-%s-%s"
SOURCE = "quickmt’s models (Hugging Face: quickmt, one repository for each direction)"
LICENCE = "CC-BY-4.0"
ENGINE_NAME = "CTranslate2 4.8.2"
ENGINE_LICENCE = "MIT"

# (revision, {file: (sha256, bytes)}) of each direction
PINS = {
    "fa-en": ("8faff595e128f8377c1de9371caef546c48fe4c2", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("091265c533b556b8c9d111519dd8142ff49e901256e35613876ce92679c91487", 407101843),
        "source_vocabulary.json": ("faeaa74bc84e3f5e131c12fb48a86ca732901d15b9f2aab43a92d4add01ae980", 1159068),
        "src.spm.model": ("a0b876dcd23cce26a8b2dd35f3de1bea3dada039d27753498f5388960a97aa3f", 889048),
        "target_vocabulary.json": ("2f71c8e837415d2fccdf0dae5be59e340cc7b704f0735a6c3593391f8b71a8d1", 548114),
        "tgt.spm.model": ("53931998683cf961ec8a9d3327deb4021d5bc12be2f2650758bb9a35dd828599", 805200),
    }),
    "en-fa": ("e6b227180baab6a3e3ca9a07e08c96debb40bbe7", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("ed71bb84740363f63d21a2b626e6b3440e39e5653d21768d4a59f30cd8eb73f1", 401699775),
        "source_vocabulary.json": ("d77f59608efb9961c1648e967306c1f82bc46efc7592de87d9857764a42a9e76", 338638),
        "src.spm.model": ("8595a973d0f43dd25225a0eb3411ffbdf8ae4736e41d800995b1d25ac2c6019a", 588878),
        "target_vocabulary.json": ("2a7940f6f06ef49a59e2941fce9de0017cd47fe661d4cf8855f9982f43f68cda", 716904),
        "tgt.spm.model": ("6aedb8783f67ae6310ebe5f9c0798f6fcdf7bfcff877d548d039d7bc53ca6548", 640837),
    }),
    "ar-en": ("a1542c88d817d641a2acf2b8952bc892144882c0", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("2c4e6f5d86de0d9d6c23c54768d7ab6bd20fb7a36099c987368d6a9f45c32da1", 407101843),
        "source_vocabulary.json": ("1d31fe3264650f0e839b072f0d55059934fdd01b016b2616cf5afc66bd4ba8a4", 1205230),
        "src.spm.model": ("1a510ccfeb5cf06584327b9c2482ed0a4111d06348a56e28d165165b6dabe520", 901383),
        "target_vocabulary.json": ("b099813467f7c6dbf00414324904782d55dac0f4c4635e440c4d36cb0f383825", 546670),
        "tgt.spm.model": ("8c793ee4a6d01a8b3fcd24d246a1580febf053747e44eefe99606974957cfdaa", 806180),
    }),
    "en-ar": ("37f2b37486c29b457971295d7711b5ac1869775d", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("2b053bf9e989a3685f902eafac1d8128f8fcf833b90fdd142254f08bd73ca5af", 360843109),
        "source_vocabulary.json": ("59b2accfaba2b0a8171deed0cce56afdf41d5d724da68c63057b2035c512cbbe", 339573),
        "src.spm.model": ("acf054421b5ed52bd6aee14564fb8595b9a6b492df669e971d43fba9edb33c16", 589684),
        "target_vocabulary.json": ("5437c4de92543211144f9319f234bf2bcacda2ea454c3b26453da97d4d76e833", 731023),
        "tgt.spm.model": ("c7b8bf117088a901628696f60ddd15e047057ccbdcf9b0996ca19e2779a234c7", 642429),
    }),
    "ja-en": ("e9ae594ff322d95254d730867c6166b25fd2c704", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("d11276f68986d951edc1e5b4b634e00f1f9c493eb14519598be975630965eb47", 407101843),
        "source_vocabulary.json": ("991033d8ce6387bea59e2eb5baa1619a0fd7f0fdba00829d6b36de41664cfecd", 749282),
        "src.spm.model": ("438e5f7fd498d76b057ca8b6759470b82eb3855b81a67718face917407b31ff5", 816774),
        "target_vocabulary.json": ("ddf086241bf6d962dabbc1eb8cfb07dfdacc4dfb68864ff82d6ebe842959abf8", 538306),
        "tgt.spm.model": ("d2e58f48c0d030d6b4e6b183ebca7068704ef9cce640f090abfea4ac9ea11da0", 797948),
    }),
    "en-ja": ("c09e98b8438a239a8210060114cea19c426c0559", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("a2653ed557273846433473e87bc35e482d956dd529be02faafc0ab9597816585", 401699775),
        "source_vocabulary.json": ("b896ae8632a0ebb369c5982658c3bd94eefa01e4574ccd659d87272498bbe743", 332239),
        "src.spm.model": ("01dc857df9df5987bec61812d1fbc2e78ad530346c09fe3ffaf27184358ab8fd", 583983),
        "target_vocabulary.json": ("b130ef6213111d052be24288d6a0ac1eecf2b0bbe54cc4f7d63b56d2bd57c334", 435375),
        "tgt.spm.model": ("cbd449d7e92d850f6d36efeafb40cea3a8468f55db0ca751ee4ece0ceb70d19b", 583133),
    }),
    "zh-en": ("c27cc8024e01a047733a1e34796e2ab19d74b237", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("e7cac9c2bc585e476d8fe47af11ed76723d4b5cf69ccef8f5ff821fb3ec05000", 407101843),
        "source_vocabulary.json": ("f535f57bbdb306027e9ebbe8d8a41a9f9d3b9465279c903b42de7e50186ad522", 554957),
        "src.spm.model": ("56159dc3a8607805f0e3f2cf4c91f37ee221e91fb824ebb362622d22185872cb", 720056),
        "target_vocabulary.json": ("578cfc6b44f8e22a8556a19487adbc5b3935ecfaad310bc2dd79ad2b93c5b9f3", 532214),
        "tgt.spm.model": ("c23dc1aa66b7b98263da867137a7eb41d5e4573984fb100c0b295f3010381823", 792100),
    }),
    "en-zh": ("f48b69e53866b717607b59f94350e9aae3ed021c", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("433e7c41b63223f2d4600c740ce2a00a1bbe6dba1190a5fc10e8cc245e2ef387", 409972810),
        "source_vocabulary.json": ("3c0b368639ef67a374f38e572fe5a0cb001fc0ec99f16787065258be59179a10", 542122),
        "src.spm.model": ("c373f1d78753313b0dbc337058bf8450e1fdd6fe662a49e0941affce44ec14c5", 800955),
        "target_vocabulary.json": ("a3ef04026e4342b7ccc88dececdcdddbca0835b087ac2e7a9a54b08c01ff6d9f", 590619),
        "tgt.spm.model": ("23d03d562fc3f8fe57e497dac0ece4827c254675a80c103fc4bb4040638ceb67", 733978),
    }),
    "hi-en": ("cba561da04c37da2ea01d613f0dfdc39e697a2be", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("161616ff429b3c614b7c073cb396d3bfe2fc9eaaa78e98a3a68f180d797ee645", 401699775),
        "source_vocabulary.json": ("5edb25fce28850ec18fdca08e3598dc9935c9f2513ad84c697caa64ce7fca2d4", 717733),
        "src.spm.model": ("5bf816522cc2183f2b179621f1c791ac610aa01a348f286ba7fe1945f26a3171", 725360),
        "target_vocabulary.json": ("e7bf59372aff4820a2ed06a97ca3bf681f5ff1663e485321a37f0c773c5ef9bd", 335045),
        "tgt.spm.model": ("134b26724a53a8f16871e33194f99d31a8729550f6dcfba80ef947516c8f0c04", 586288),
    }),
    "en-hi": ("a14775ba7ab46154704d6ca1670dfeeae74bcf61", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("e9c6ae2e89351fd15a5493ec12ea88093f853f88577a1566e15989b5a67ea675", 401699775),
        "source_vocabulary.json": ("e7bf59372aff4820a2ed06a97ca3bf681f5ff1663e485321a37f0c773c5ef9bd", 335045),
        "src.spm.model": ("134b26724a53a8f16871e33194f99d31a8729550f6dcfba80ef947516c8f0c04", 586288),
        "target_vocabulary.json": ("5edb25fce28850ec18fdca08e3598dc9935c9f2513ad84c697caa64ce7fca2d4", 717733),
        "tgt.spm.model": ("5bf816522cc2183f2b179621f1c791ac610aa01a348f286ba7fe1945f26a3171", 725360),
    }),
    "tr-en": ("b6635b1f14ca99098802711078e2f0966ee741d2", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("7151fa84b90fe90dc99dae1f7bba3c0b416d3d70cc3ce0ae80f60c543c625745", 401699775),
        "source_vocabulary.json": ("e8ae340558f907c249f17fd82c002e742b3a0cebb96f2cd72561749cdbaee521", 407444),
        "src.spm.model": ("453f064230753d99aecab739b8de017e91836692acd2566812de6f96ffa83f26", 604393),
        "target_vocabulary.json": ("d4c23c0b330328199b2bc2dfed7eff3ae8b163314b0ee6d24f8a03f60687b55e", 335254),
        "tgt.spm.model": ("5c4b6f8bf657c61b0219015022eba70ae06f19c7ae4ac9bd7dbacdb9bafa2ea4", 586127),
    }),
    "en-tr": ("32ae64a2a1373c6057dac8d641cba8e10d0549c6", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("79394af8333ac9a41cda7813cd7e00c3c324e228aac34dcb7d03afce146ef5d2", 401699775),
        "source_vocabulary.json": ("d4c23c0b330328199b2bc2dfed7eff3ae8b163314b0ee6d24f8a03f60687b55e", 335254),
        "src.spm.model": ("5c4b6f8bf657c61b0219015022eba70ae06f19c7ae4ac9bd7dbacdb9bafa2ea4", 586127),
        "target_vocabulary.json": ("e8ae340558f907c249f17fd82c002e742b3a0cebb96f2cd72561749cdbaee521", 407444),
        "tgt.spm.model": ("453f064230753d99aecab739b8de017e91836692acd2566812de6f96ffa83f26", 604393),
    }),
    "de-en": ("6ace72ec968c57d0a2d0545b1f18a8f5801ae705", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("50b1a9c0d09d49b71242750ccb8b68d312d976302b7989157b07f7df1ef8dcf3", 360843109),
        "source_vocabulary.json": ("e9fba650962da9f40cf1d08b60d68feeb6750e012c99a10f2581e5a39828c5d6", 349437),
        "src.spm.model": ("4a4a9e3dd26d6562764eb2678f95766afbab48354ddb5b7d63cb7cf7a02cf56a", 595491),
        "target_vocabulary.json": ("fbf038a41890a9dc9cde50e685e7943eb79d53ab868dbd875807572655a2e79e", 336680),
        "tgt.spm.model": ("eaf7051931aaca182561ba5a63c5674424971d0d6001ab57facb194fe6c941bf", 586141),
    }),
    "en-de": ("3a8051ab98fd7d24480e2b3e747edb03f87152af", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("f376421d5851fd4b130025c5469a1a2772c8950f560d77383548684802d73533", 360843109),
        "source_vocabulary.json": ("fbf038a41890a9dc9cde50e685e7943eb79d53ab868dbd875807572655a2e79e", 336680),
        "src.spm.model": ("eaf7051931aaca182561ba5a63c5674424971d0d6001ab57facb194fe6c941bf", 586141),
        "target_vocabulary.json": ("e9fba650962da9f40cf1d08b60d68feeb6750e012c99a10f2581e5a39828c5d6", 349437),
        "tgt.spm.model": ("4a4a9e3dd26d6562764eb2678f95766afbab48354ddb5b7d63cb7cf7a02cf56a", 595491),
    }),
    "es-en": ("56dc7a38e1929685ce12302f75cbeb153fe32709", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("309bbb55ecb269d151a6cf72db8df85d8f28a5e79e0510f3b9cdcf2fdcac8cb8", 401699775),
        "source_vocabulary.json": ("e3e561180d2c23b2d4b5453ad4785ac15bae4a5dba047dcf468dce7c09debce7", 362373),
        "src.spm.model": ("515603821dd149cb66b99febbe4bbb05b9c7819943621d1f66c28ca2270a47e9", 603700),
        "target_vocabulary.json": ("b75f147e85a45a5eefa2d216e902e7f56631a5529a2eecf2542fc1f90592c5e8", 341401),
        "tgt.spm.model": ("c26488c6db0bdca05f0e9e8edf43e8bdb4f78fc5c41c51749f88aefa6a1d030b", 593820),
    }),
    "en-es": ("430b78899a30bf5a867dffd407c64b028bbaebf4", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("a609e71626f9629e7d8cbf76f0961b32f87268e1e4e9548c3ef2de061dece10e", 401699775),
        "source_vocabulary.json": ("b75f147e85a45a5eefa2d216e902e7f56631a5529a2eecf2542fc1f90592c5e8", 341401),
        "src.spm.model": ("c26488c6db0bdca05f0e9e8edf43e8bdb4f78fc5c41c51749f88aefa6a1d030b", 593820),
        "target_vocabulary.json": ("e3e561180d2c23b2d4b5453ad4785ac15bae4a5dba047dcf468dce7c09debce7", 362373),
        "tgt.spm.model": ("515603821dd149cb66b99febbe4bbb05b9c7819943621d1f66c28ca2270a47e9", 603700),
    }),
    "fr-en": ("ba92e016536cea8568e9e37d34e1d4f74836ee84", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("c0657044846861a905f959bb4950a155e0a41c2bf6187a2c47fa86e2a79d3582", 407101843),
        "source_vocabulary.json": ("2db04eb1c1e54445849650261a574f040310eac9a1a83ad0f53b46bda47f704c", 583802),
        "src.spm.model": ("1e41eb3cab1f4e5caf55370cd23362ace5839cec791411da61d159365b6a6451", 816271),
        "target_vocabulary.json": ("870a0475551dd81f82a410f7bade1d1be07441e603bd4bd43dd7601741d2edfe", 538710),
        "tgt.spm.model": ("ce51817f4aabdac074cccee54167581e681e9cbade82b563d70d64f7be958e4d", 799063),
    }),
    "en-fr": ("ca99647b9788aac9bb9026b0c5026c2ccfaebf14", {
        "config.json": ("f58dee050c641f595c14d9b45fca84206ced9d5220bb71ba4b1fc3670db51e14", 222),
        "joint.spm.model": ("19bab02bdbc41207bd3fabf86e20e691e978f78725d898c42de586b67cdaed02", 1146015),
        "model.bin": ("8e9e6b469af7bbafdd6fbbf1cabfabcd278e74b5acb637d4c2ea3e41f004b023", 381336824),
        "shared_vocabulary.json": ("af752754771af57c88f3f15e750b3ab9e7708a6d3b6742952afd0188405e2bf3", 905629),
    }),
    "it-en": ("f21714952095425f37d644d66266ff57711a6108", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("21873987a0bbc65658e63823a4637b9e15b2a98030b84e9fb42a5c2566bfcd5c", 401699775),
        "source_vocabulary.json": ("2322709bdc6bda37e56f3a60edf9848eeeda0ba9b11005589f300380778ac635", 347173),
        "src.spm.model": ("47b20d73c2224922ffef2d6f4bbe72810d7f75c80281dcea17515fc25a7a7bb9", 598389),
        "target_vocabulary.json": ("f56126b35292a9b672217719817e171de5e20cf27b372de4b707f79838ce1c2d", 334527),
        "tgt.spm.model": ("352edbef8a5896ac750aa1318696d770c15c85d79116c94b4872086a1de94b2d", 586485),
    }),
    "en-it": ("bf1a04b162741cf5fd66d274672f5f0b6e51348c", {
        "config.json": ("66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69", 223),
        "model.bin": ("def57a69faad1db092d1ac8ad7db1a9ee056e77625ab3dca0d2d1ac22d6c1f37", 401699775),
        "source_vocabulary.json": ("f56126b35292a9b672217719817e171de5e20cf27b372de4b707f79838ce1c2d", 334527),
        "src.spm.model": ("352edbef8a5896ac750aa1318696d770c15c85d79116c94b4872086a1de94b2d", 586485),
        "target_vocabulary.json": ("2322709bdc6bda37e56f3a60edf9848eeeda0ba9b11005589f300380778ac635", 347173),
        "tgt.spm.model": ("47b20d73c2224922ffef2d6f4bbe72810d7f75c80281dcea17515fc25a7a7bb9", 598389),
    }),
}

# WHAT IT NEEDS IN MEMORY WHILE IT WORKS, MEASURED on 2026-12-11: the worker's peak (VmHWM) with each of the
# twenty models loaded in 8 bits and three sentences translated, 460 to 593 MiB (English to French the most), on
# Linux x86_64; rounded up.  A sentence took 0.02 to 0.05 s there (4 threads), a model 0.5 s to load from a
# warm disk.
MEMORY = 650_000_000
MEASURED_ON = "2026-12-11, Linux x86_64, CTranslate2 4.8.2, int8, 4 threads: peak 621,740,032 bytes (en-fr)"

PROVIDER = {
    "id": "quickmt",
    "name": "quickmt",
    "source": SOURCE, "licence": LICENCE,
    "engine": "ct2server",
    "engine_name": ENGINE_NAME, "engine_licence": ENGINE_LICENCE,
    "runs": "server",
    "sentences": True,
    "memory": MEMORY,
    # THE SIGN IT KEEPS BETWEEN CHUNKS most often (lib/glossscore.py segmented, measured 2026-12-23)
    "segment_sign": "slash",
    # WHAT A READER SHOULD KNOW OF ITS RELIABILITY: only what is known (the brief's default 10)
    # the owner, 2026-12-11: "remove the "and Parseh has not measured how often is wrong" as well as "Parseh has not
    # measured this translator"" -- the line says only that a machine made it and no person checked it
    "reliability": "A machine made it, and no person checked it.",
}


def present():
    """Not in the app mode: it runs a program of its own."""
    return ct2translate.present()


def folder(a, b):
    import translators
    return os.path.join(translators.MT_DIR, "quickmt", "%s-%s" % (a, b))


def _files(a, b):
    return PINS["%s-%s" % (a, b)][1]


def can(a, b):
    return "%s-%s" % (a, b) in PINS


def why_none(a, b):
    if a == b:
        return "A translation is between two languages."
    if "ca" in (a, b):
        return "quickmt has no Catalan model."
    return ("quickmt's models go only to and from English, and %s → %s is not among them."
            % (languages.get_or_default(a).name, languages.get_or_default(b).name))


def available(a, b):
    return can(a, b) and ct2translate.model_ready(folder(a, b), _files(a, b)) and ct2translate.ready()


def installed():
    return sorted(tuple(k.split("-")) for k in PINS if available(*k.split("-")))


def about(a, b):
    m = ct2translate.about(folder(a, b)) if can(a, b) else {}
    return dict(m, version=str(m.get("revision", ""))[:7]) if m else {}


def size(a, b):
    return ct2translate.folder_size(folder(a, b)) if can(a, b) else 0


def plan(a, b, probe=True):
    if not can(a, b):
        raise SystemExit("getquickmt: %s" % why_none(a, b))
    return ct2translate.plan(folder(a, b), _files(a, b))


def build(a, b, say=print, progress=None, cancel=None):
    if not can(a, b):
        raise SystemExit("getquickmt: %s" % why_none(a, b))
    say("  %s to %s, quickmt's model" % (languages.get_or_default(a).name, languages.get_or_default(b).name))
    rev, files = PINS["%s-%s" % (a, b)]
    return ct2translate.build(folder(a, b), REPO % (a, b), rev, files,
                              {"from": a, "to": b, "source": SOURCE, "licence": LICENCE, "engine": ENGINE_NAME},
                              say=say, progress=progress, cancel=cancel)


def discard(a, b):
    return ct2translate.discard(folder(a, b)) if can(a, b) else 0


def remove(a, b):
    return ct2translate.remove(folder(a, b)) if can(a, b) else 0


def engine():
    """No engine of its own to list: it runs in the speech program, which has its own row (Speech to text)."""
    return None


def translate(a, b, texts):
    return ct2translate.translate(folder(a, b), "pieces", MEMORY, "quickmt", texts)


def translate_n(a, b, texts, n=4, prefixes=None):
    """[[(answer, score)]] per text: the beam's first n answers, each after its forced beginning (lib/glossown.py)."""
    return ct2translate.translate_n(folder(a, b), "pieces", MEMORY, "quickmt", texts, n, prefixes)


def score(a, b, items, eos=True, per_piece=False):
    """[(source, target)] -> [(log-probability, pieces)] (lib/glossscore.py)."""
    return ct2translate.score(folder(a, b), "pieces", MEMORY, "quickmt", items, eos=eos, per_piece=per_piece)
