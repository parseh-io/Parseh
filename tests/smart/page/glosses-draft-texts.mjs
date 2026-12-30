// SPDX-License-Identifier: GPL-3.0-or-later
/* Three small texts and one transcript, with the glosses a chatbot would write for them in Parseh's own schemes (docs/lang/):
   what page/glosses-draft.mjs makes a book and a video from. */
export const TEXTS = [
  {code: 'fa', name: 'Persian', folder: 'persian', slug: 'yek-ruz-e-xub',
   title: 'یک روز خوب', title_latin: 'Yek ruz-e xub', title_en: 'A good day',
   text: 'امروز هوا خیلی خوب است. من با دوستم به پارک می‌روم.\n\n' +
         'در پارک بچه‌ها بازی می‌کنند. ما روی نیمکت می‌نشینیم و چای می‌نوشیم.',
   gloss: {
     'امروز هوا خیلی خوب است.': {tr: 'emruz havā xeyli xub ast',
       voc: String.raw`\dw{امروز}{emruz} today; \dw{هوا}{havā} weather; \vb{بودن}{budan}{باش}{bāš}{بود}{bud}{to be}`,
       en: 'the weather is very good today.'},
     'من با دوستم به پارک می‌روم.': {tr: 'man bā dust-am be pārk mi-ravam',
       voc: String.raw`\dw{دوست}{dust} friend, \nobreak+\,enclitic \textit{-am} my; \vb{رفتن}{raftan}{رو}{rav}{رفت}{raft}{to go}`,
       en: 'I am going to the park with my friend.'},
     'در پارک بچه‌ها بازی می‌کنند.': {tr: 'dar pārk bačče-hā bāzi mi-konand',
       voc: String.raw`\dw{بچه}{bačče} child, \nobreak+\,pl.\,\textit{-hā}; \vb{کردن}{kardan}{کن}{kon}{کرد}{kard}{}\bw{بازی}{bāzi}{to play}`,
       en: 'in the park the children are playing.'},
     'ما روی نیمکت می‌نشینیم و چای می‌نوشیم.': {tr: 'mā ru-ye nimkat mi-nešinim va čāy mi-nušim',
       voc: String.raw`\dw{نیمکت}{nimkat} bench; \vb{نشستن}{nešastan}{نشین}{nešin}{نشست}{nešast}{to sit}; \vb{نوشیدن}{nušidan}{نوش}{nuš}{نوشید}{nušid}{to drink}`,
       en: 'we sit on a bench and drink tea.'},
   },
   more: 'بعد از ظهر به خانه برمی‌گردیم.',
   chapter2: 'فردا باران می‌بارد. ما در خانه کتاب می‌خوانیم.'},
  {code: 'ja', name: 'Japanese', folder: 'japanese', slug: 'ii-hi',
   title: 'いい日', title_latin: 'Ii hi', title_en: 'A good day',
   text: '今日は天気がいいです。友達と公園へ行きます。\n\n' +
         '公園では子供たちが遊んでいます。ベンチに座って、お茶を飲みます。',
   gloss: {
     '今日は天気がいいです。': {kana: 'きょうはてんきがいいです。', tr: 'kyō wa tenki ga ii desu.',
       voc: String.raw`\dw{今日}{kyō} today; \dw{天気}{tenki} weather; \pw{が} marks the subject`,
       en: 'the weather is nice today.'},
     '友達と公園へ行きます。': {kana: 'ともだちとこうえんへいきます。', tr: 'tomodachi to kōen e ikimasu.',
       voc: String.raw`\dw{友達}{tomodachi} friend; \dw{公園}{kōen} park; \pw{へ} to, read \textit{e}; \vb{行く}{iku}{行き}{iki}{行って}{itte}{to go (godan; intr.)}`,
       en: 'I am going to the park with a friend.'},
     '公園では子供たちが遊んでいます。': {kana: 'こうえんではこどもたちがあそんでいます。', tr: 'kōen de wa kodomotachi ga asonde imasu.',
       voc: String.raw`\dw{子供}{kodomo} child, \nobreak+\,\textit{-tachi} plural; \vb{遊ぶ}{asobu}{遊び}{asobi}{遊んで}{asonde}{to play (godan; intr.)}`,
       en: 'in the park the children are playing.'},
     'ベンチに座って、お茶を飲みます。': {kana: 'ベンチにすわって、おちゃをのみます。', tr: 'benchi ni suwatte, ocha o nomimasu.',
       voc: String.raw`\vb{座る}{suwaru}{座り}{suwari}{座って}{suwatte}{to sit (godan; intr.)}; \dw{お茶}{ocha} tea; \vb{飲む}{nomu}{飲み}{nomi}{飲んで}{nonde}{to drink (godan; tr.)}`,
       en: 'we sit on a bench and drink tea.'},
   },
   more: '夕方、家に帰ります。',
   chapter2: '明日は雨です。家で本を読みます。'},
  {code: 'zh', name: 'Chinese', folder: 'chinese', slug: 'hao-rizi',
   title: '好日子', title_latin: 'Hao rizi', title_en: 'A good day',
   text: '今天天气很好。我和朋友去公园。\n\n' +
         '孩子们在公园里玩。我们坐在树下喝茶。',
   gloss: {
     '今天天气很好。': {tr: 'jīntiān tiānqì hěn hǎo.',
       voc: String.raw`\dw{今天}{jīntiān} today; \dw{天气}{tiānqì} weather; \dw{很}{hěn} very`,
       en: 'the weather is very good today.'},
     '我和朋友去公园。': {tr: 'wǒ hé péngyǒu qù gōngyuán.',
       voc: String.raw`\dw{朋友}{péngyǒu} friend; \dw{去}{qù} to go; \dw{公园}{gōngyuán} park`,
       en: 'I am going to the park with a friend.'},
     '孩子们在公园里玩。': {tr: 'háizimen zài gōngyuán lǐ wán.',
       voc: String.raw`\dw{孩子们}{háizimen} children; \dw{在}{zài} at, in; \dw{玩}{wán} to play`,
       en: 'the children are playing in the park.'},
     '我们坐在树下喝茶。': {tr: 'wǒmen zuò zài shùxià hēchá.',
       voc: String.raw`\dw{坐}{zuò} to sit; \dw{树下}{shùxià} under a tree; \dw{喝茶}{hēchá} to drink tea`,
       en: 'we sit under a tree and drink tea.'},
   },
   more: '晚上我们回家。',
   chapter2: '明天会下雨。我们在家看书。'},
];
// The video: a plain English opening line, then three captions of Persian as
// YouTube gives them (no harakat), one of them two sentences
export const VIDEO = {
  id: 'dRfT0e2eFa1', code: 'fa',
  transcript: '0:00\nWelcome to a short Persian lesson\n0:04\nسلام، حال شما چطور است؟\n' +
              '0:09\nمن خوبم، ممنون. شما چطورید؟\n0:15\nامروز هوا خیلی خوب است.\n',
  // the video's voc is plain text: headword, sound, meaning
  gloss: {
    'سلام، حال شما چطور است؟': {tr: 'salām, hāl-e šomā četowr ast',
      voc: 'سلام salām hello (peace) · حال hāl state, how one is · چطور četowr how', en: 'hello, how are you?'},
    'من خوبم، ممنون.': {tr: 'man xub-am, mamnun',
      voc: 'خوب xub good, + -am I am · ممنون mamnun thankful, thanks', en: "I'm fine, thanks."},
    'شما چطورید؟': {tr: 'šomā četowr-id',
      voc: 'چطور četowr how, + -id you (pl./polite) are', en: 'how are you?'},
  },
  // the one filled by hand, the meaning first, the rest later
  hand: {fa: 'امروز هوا خیلی خوب است.', en: 'the weather is very good today.', tr: 'emruz havā xeyli xub ast'},
};

