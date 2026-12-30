// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DEVICE KIT'S WORDS (lib/devkit.js Devkit.jobWords): what a job's card says for a job as /__jobs/state gives it.
   The kit on the screen: page/kit.mjs. */
import { fn, script } from '../fn.mjs';

const {Devkit} = script('lib/devkit.js');
const NOW = 1000;
const words = (j, now = NOW) => Devkit.jobWords({taken_by_name: 'Desk', args: {}, heard: NOW - 10, ...j}, now);
const steps = j => words(j).steps.map(s => s.t + ':' + s.s).join(',');

fn('a job\'s card names the computer', t => {
  const said = [
    [{state: 'taken', stage: 'person'}, 'Waiting for somebody at Desk', /^It cannot record YouTube by itself/],
    [{state: 'taken', stage: 'recording', progress: [100, 192]}, 'Recording on Desk', /^1:40 of 3:12 · it takes as long as the video/],
    [{state: 'taken', stage: 'transcribing'}, 'Transcribing on Desk', /^Speech to text is writing it\.$/],
    [{state: 'taken', stage: 'review'}, 'Waiting for the review on Desk', /^Speech to text is done/],
    [{state: 'taken', kind: 'latex-draw'}, 'Being drawn on Desk', /^At work\.$/],
    [{state: 'done'}, 'Made on Desk', /^It is here\.$/],
    [{state: 'failed', reason: 'it broke'}, 'Not made', /^Desk said: it broke\.$/],
    [{state: 'cancelled'}, 'Cancelled', /Desk was told\.$/],
    [{state: 'waiting', asked_at: NOW - 5}, 'Sent to Desk', /^Waiting for it to start\.$/],
    [{state: 'waiting', stage: 'sending', sending: [40e6, 2.5e9]}, 'Sending the film to Desk', /^40 MB of 2\.5 GB\. Keep Parseh open/],
    [{state: 'waiting', stuck: true, say: 'waiting for its disk', asked_at: NOW - 5}, 'Waiting for Desk', /^Waiting for its disk\.$/],
    [{state: 'waiting', asked_at: NOW - 61, heard_partner: NOW - 7200}, 'Waiting for Desk', /^Desk is away: last heard 2 h ago\. .*nothing is lost meanwhile\.$/],
  ];
  for (const [j, title, line] of said) {
    const w = words(j), what = `${j.state}${j.stage ? ', ' + j.stage : ''}${j.kind ? ', ' + j.kind : ''}${j.stuck ? ', stuck' : ''}${j.heard_partner ? ', away' : ''}`;
    t.eq(w.title, title, 'the card\'s title: ' + what);
    t.has(w.line, line, 'the card\'s line: ' + what);
  }
  t.eq(words({state: 'taken', stage: 'recording', progress: [100, 192]}).bar, [100, 192], 'a bar where the computer counts');
  t.eq(words({state: 'taken', stage: 'person'}).bar, null, 'and none where it does not');
  t.eq(['done', 'failed', 'cancelled', 'taken'].map(state => words({state}).end), ['done', 'failed', 'cancelled', ''], 'what has ended is known as ended');
});
fn('a state heard long ago says when', t => {
  const at = s => words({state: 'taken', stage: 'transcribing', heard: NOW - s}).line;
  t.has(at(900), '(last heard 15 min ago)', 'a state heard long ago says when');
  t.lacks(at(60), 'last heard', 'and one heard a minute ago does not');
  t.lacks(words({state: 'failed', heard: 1}).line, 'last heard', 'nor one that has ended');
});
fn('the steps of a transcript', t => {
  const kind = 'record-transcribe';
  t.eq(steps({kind, state: 'taken', stage: 'review', args: {review: true}}), 'Sent:past,Recorded:past,Transcribed:past,Reviewed there:now,Back here:next', 'the steps of a reviewed transcript');
  t.eq(steps({kind, state: 'taken', stage: 'recording'}), 'Sent:past,Recorded:now,Transcribed:next,Back here:next', 'without a review: no step for it');
  t.eq(steps({kind, state: 'done'}), 'Sent:past,Recorded:past,Transcribed:past,Back here:past', 'done: every step behind');
  t.eq(steps({kind, state: 'waiting'}), 'Sent:now,Recorded:next,Transcribed:next,Back here:next', 'waiting: still at the first');
  t.eq(steps({kind: 'transcribe', state: 'waiting', stage: 'sending', sending: [1, 2], args: {film_name: 'a.mp4'}}), 'Film sent:now,Sent:next,Transcribed:next,Back here:next', 'a film of one\'s own: it is sent first');
  t.eq(steps({kind: 'latex-draw', state: 'taken'}), '', 'another kind of job has no steps');
});
