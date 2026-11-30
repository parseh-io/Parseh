// SPDX-License-Identifier: GPL-3.0-or-later
/* Both add pages take the same original tracks, and keep the signed addresses on the server. */
window.ParsehSubtitleTracks = function (options) {
  var box = document.getElementById('youtube-subtitles'), get = box.querySelector('button');
  var label = box.querySelector('label'), select = box.querySelector('select'), status = box.querySelector('[role=status]');
  var serial = 0, context = '', wait = options.wait || 30000;
  function others() {
    return (options.otherWays && options.otherWays()) || 'You can paste a transcript or choose a subtitle file.';
  }
  function key() { return JSON.stringify([options.url(), options.lang(), box.hidden]); }
  function reset() {
    if (context === key()) return;
    context = key(); serial++;
    select.replaceChildren(); label.hidden = true; get.disabled = false; status.textContent = '';
  }
  async function load(list) {
    reset();
    var request = ++serial, source = context, original = options.field.value;
    var current = function () { return request === serial && key() === source; };
    async function ask(track) {
      // Parseh gives YouTube 20 seconds; the page gives Parseh 30, so a silent network is a verdict, not a wait.
      var stop = new AbortController(), timer = setTimeout(function () { stop.abort(); }, wait), r, data = null;
      var late = 'Parseh did not answer within ' + Math.round(wait / 1000) + ' seconds.';
      try {
        r = await fetch('/youtube/api/subtitles', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({url: options.url(), lang: options.lang(), track: track}), signal: stop.signal});
      } catch (e) {
        clearTimeout(timer);
        throw Error(stop.signal.aborted ? late : 'Parseh could not be reached.');
      }
      try { data = await r.json(); } catch (e) { if (stop.signal.aborted) throw Error(late); }
      finally { clearTimeout(timer); }
      if (!data || typeof data !== 'object') throw Error('Parseh sent an answer this page could not read (HTTP ' + r.status + ').');
      if (!r.ok || !data.ok) throw Error(data.error || 'Parseh could not read the subtitle tracks (HTTP ' + r.status + ').');
      return data;
    }
    get.disabled = true;
    try {
      if (list) {
        select.replaceChildren(); label.hidden = true;
        status.textContent = 'Asking YouTube for its subtitle tracks…';
        var tracks = (await ask()).tracks;
        if (!current()) return;
        if (!tracks.length) { status.textContent = 'YouTube has no original subtitles for this video. Paste a transcript or choose a subtitle file.'; return; }
        tracks.forEach(function (t) {
          var text = t.automatic ? t.name.replace(/\s*\(auto-generated\)$/i, '') : t.name;
          if (t.automatic && !/automatic/i.test(text)) text += ' (automatic)';
          var opt = new Option(text, t.id); opt.dir = 'auto'; select.add(opt);
        });
        label.hidden = tracks.length === 1 && tracks[0].lang.split('-')[0] === options.lang().split('-')[0];
        if (tracks[0].lang.split('-')[0] !== options.lang().split('-')[0]) {
          select.insertBefore(new Option('Choose a track', ''), select.firstChild); select.value = '';
          status.textContent = 'YouTube has no original track in the selected language. Choose a track to use.'; return;
        }
      }
      if (!select.value) return;
      var name = select.selectedOptions[0].textContent;
      status.textContent = 'Getting ' + name + ' subtitles…';
      var data = await ask(select.value);
      if (!current()) return;
      if (original !== options.field.value) { status.textContent = 'The transcript changed while YouTube was answering. Get the subtitles again to replace it.'; return; }
      options.use(data);
      status.textContent = name + ' · ' + data.lines + (data.lines === 1 ? ' line' : ' lines') + (data.words ? ', with word times.' : '.');
    } catch (e) {
      if (current()) status.textContent = e.message + ' ' + others();
    } finally {
      if (request === serial) get.disabled = false;
    }
  }
  get.addEventListener('click', function () { load(true); });
  select.addEventListener('change', function () { load(false); });
  return reset;
};
