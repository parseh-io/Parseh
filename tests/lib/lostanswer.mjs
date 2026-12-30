// SPDX-License-Identifier: GPL-3.0-or-later
/* ONE ANSWER LOST, and what the page does after it (a0.8.8): a page that follows a job asks how far it is again and
   again, and one answer that did not come ended the following on many of them, the page left saying "3 of 10" until it
   was loaded again.  lose() takes ONE answer away -- the network gone for a moment (`cut`), or a server error (`500`) --
   from the first question `when` says yes to (after `skip` of them), and lets every other one through.

     const l = await lose(page, '**\/texts/api/task**', 'cut');
     ... press ...
     await until(() => l.lost, 'an answer lost');
     ... what the page says in the end, with no reload ...
     await l.off();

   '404' is not lost: it is an answer that refuses, and the end of what is followed. */
export const WAYS = ['cut', '500'];
const NAMED = {cut: 'one answer lost', 500: 'one server error'};
export const named = how => NAMED[how];

export async function lose(page, url, how, {when = () => true, skip = 0} = {}) {
  const me = {lost: false, after: 0};              // after: how often it was asked again
  const one = async route => {
    if (me.lost) { me.after++; return route.fallback(); }
    if (!when(route.request()) || skip-- > 0) return route.fallback();
    me.lost = true;
    return how === 'cut' ? route.abort('connectionfailed')
      : route.fulfill({status: Number(how), contentType: 'application/json',
                       body: JSON.stringify({ok: false, error: how === '404' ? 'no such thing here' : 'the test\'s server error'})});
  };
  await page.route(url, one);
  me.off = () => page.unroute(url, one);
  return me;
}
