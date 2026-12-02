// The help page (/help): the one manual a learner has, offline, written as content here. main.js gives it a route,
// the nav entry and a link or two; nothing else. It is drawn even when the program has stopped (the page is already
// loaded, or the service worker has it), since that is when it is needed most.
// Two rules hold it to the app (tests/test_help.py): every button or page name it quotes goes through nm() and must
// be found word for word in the app's own files, and every number it states comes from N, each compared there with
// the constant it repeats. Where the server has already said something (where your progress is kept, the exam each
// course follows, the steps to add a voice), the page shows that, not a copy.
import { WINDOWS_HINT } from '/voices.js';

const ESC = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
// A name as the learner sees it on a button or a page.
const nm = (s) => `<b class="help-name">${ESC(s)}</b>`;
// The start of a name the app completes itself ("Last three mock exams all 85% or better"): only ``start`` is quoted.
const nmp = (start, rest) => `<b class="help-name">${ESC(start)} ${rest}</b>`;

// Every number the help states, each the twin of a constant on the server (tests/test_help.py compares them).
export const N = {
  grace: 2,              // streak.GRACE_MAX: rest days in reserve
  graceEvery: 7,         // one rest day earned back every this many days in a row (streak._walk)
  counts: 8,             // engine.MIN_SESSION_ANSWERS: answers that make a session count for the streak
  backlog: 10,           // engine.BACKLOG_SESSIONS
  more: 5,               // "Learn 5 more today" (main.js)
  passMark: 85,          // every certificate's exam.pass_pct
  mastered: 21,          // engine.MATURE_DAYS
  known: 3,              // standing.LEARNED: right in this many sessions, known
  sureLeft: 2,           // prompts.LEFT: right answers at its reviews that take a card off "Sure, but wrong"
  margin: 14,            // pace.MARGIN_DAYS
  finalDays: 7,          // pace.FINAL_DAYS
  light: 10,             // pace.LIGHT_REVIEWS
  keepDaily: 7, keepWeekly: 8, keepMonthly: 12,       // state.KEEP_DAILY, KEEP_WEEKLY, KEEP_MONTHLY
  keepRestores: 3,       // state.KEEP_BEFORE_RESTORE
  books: 200, bookMb: 64,                              // reader.BOOKS_MAX_COUNT, BOOKS_MAX_BYTES
  listenGate: 95,        // listening.GATE, as a percentage
  listenNew: 2,          // listening.NEW_PER_DAY
};

const SECTIONS = [
  ['help-day', 'Each day'],
  ['help-session', 'In a session'],
  ['help-schedule', 'When a card comes back'],
  ['help-languages', 'Languages'],
  ['help-certs', 'Certificates'],
  ['help-finding', 'Finding things'],
  ['help-backups', 'Your progress file and backups'],
  ['help-trouble', 'When something goes wrong'],
  ['help-limits', 'What the app does not do'],
];
const TROUBLE = [
  ['help-stopped', 'The page says it is not running'],
  ['help-twice', 'Started twice, or the port is taken'],
  ['help-date', '“Check the date” on Home'],
  ['help-unsaved', 'A notice about saving at the top'],
  ['help-wrong', 'A card that is wrong'],
  ['help-sound', 'No sound, or a voice is missing'],
  ['help-book', 'A book will not import'],
  ['help-test', 'A test left unfinished'],
  ['help-cleared', 'The browser’s data was cleared'],
  ['help-tabs', 'Two tabs open'],
  ['help-sleep', 'The laptop slept during a session'],
];

const sec = (id, title, body) => `<section class="panel help-sec" id="${id}" aria-labelledby="${id}-h">
  <h2 id="${id}-h" tabindex="-1">${ESC(title)}</h2>${body}
  <p class="help-up"><a href="#help-top">Back to the contents</a></p></section>`;
const sub = (id, title) => `<h3 id="${id}" tabindex="-1">${ESC(title)}</h3>`;
const toTitle = (id) => (TROUBLE.find((t) => t[0] === id) || SECTIONS.find((s) => s[0] === id) || [id, id])[1];
const see = (id) => `<a href="#${id}">${ESC(toTitle(id))}</a>`;

function page(app, ov) {
  const A = ESC(app || 'The app');
  const b = (ov && ov.backup) || {};
  const where = b.file
    ? `<p>On this computer it is this file: <span class="folder">${ESC(b.file)}</span></p>
      <p>The automatic copies are in <span class="folder">${ESC(b.dir)}</span>, and your books in <span class="folder">${ESC(b.books)}</span>.</p>`
    : '';
  const exams = ((ov && ov.courses) || []).filter((c) => c.kind === 'cert' && c.exam);
  const examList = exams.length ? `<ul class="help-list">${exams.map((c) => `<li>${ESC(String(c.title).split(' — ')[0])}: ${ESC(c.exam.name)}, ${ESC(c.exam.code)}</li>`).join('')}</ul>` : '';

  return `<div class="help">
  <h1 id="help-top" tabindex="-1">Help</h1>
  <p class="lede dim">How ${A} works, and what to do when something goes wrong. To find a word on this page, use the browser’s own find: Ctrl+F.</p>
  <nav class="panel help-toc" aria-label="Contents"><h2>Contents</h2><ol>
    ${SECTIONS.map(([id, t]) => `<li><a href="#${id}">${ESC(t)}</a>${id === 'help-trouble'
    ? `<ol>${TROUBLE.map(([s, x]) => `<li><a href="#${s}">${ESC(x)}</a></li>`).join('')}</ol>` : ''}</li>`).join('')}
  </ol></nav>

  ${sec('help-day', 'Each day', `
    <p>Open ${nm('Home')}. The top block says what is waiting today: <b>to review</b> are cards you have met before that are due again today; <b>new</b> are cards you have not met yet. Press ${nm('Start studying')}, or Enter.</p>
    <p>A session is a short run of questions: your reviews first, then a few new cards. How long a session is, and how many new cards a day, are set on ${nm('Progress')}, under ${nm('Settings')}: ${nm('Session length')} and ${nm('New items a day, per course')}.</p>
    <p>When a session ends and more is waiting, Home says ${nm('More, if you like')}. When nothing is left it says ${nm('Done for today')} and when the next review is. ${nm('Practise weak items')} is there if you want more: practice never changes when a card is due.</p>
    <h3>Missed a day, or a week</h3>
    <p>Nothing is lost. The cards that came due while you were away wait for you; none is dropped.</p>
    <p>After a long break, while more than ${N.backlog} sessions’ worth of reviews are due, no new cards are added. Home says so in one sentence, with how many sessions the reviews are. Work through them a session a day; the new cards start again by themselves. If you want new ones anyway, ${nm('Learn 5 more today')} in the ${nm('Library')} still adds them. The daily number is a pace, not a limit: when a session ends with nothing left to review, ${nm('Learn 5 more now')} on its last screen adds five new cards and starts them at once, as often as you like.</p>
    <h3>The streak</h3>
    <p>The streak counts the days in a row on which you studied. A session counts when you finish it, or once you have answered ${N.counts} questions in it. A day with nothing scheduled counts by itself.</p>
    <p>You keep ${N.grace} rest days in reserve: a missed day spends one instead of ending the streak, and one is earned back every ${N.graceEvery} days in a row, up to ${N.grace}.</p>
    <p>Going away? On ${nm('Progress')}, under ${nm('Settings')}, ${nm('Holiday mode')}: ${nm('Start a holiday')}. It freezes the streak until you come back; studying ends it, or ${nm('End the holiday')}.</p>
    <p>The streak is only a count. Your cards and their dates do not depend on it.</p>`)}

  ${sec('help-session', 'In a session', `
    <p>The questions change as you learn a card: first you choose its meaning, then you choose the word, then you build a sentence from word tiles or type the answer from memory. A certificate also asks you to choose several answers, to put steps in order, and hands-on questions (see ${see('help-certs')}).</p>
    <p>A new card is shown first. Read it, say it aloud, then ${nm('Got it')}. If you know it already, ${nm('I know this already')}: you are then asked it typed, from memory.</p>
    <h3>Keys</h3>
    <ul class="help-list">
      <li>1 to 9 choose an answer.</li>
      <li>Enter checks what you typed, and Enter on ${nm('Continue')} goes on.</li>
      <li>S and N mark ${nm('Sure')} or ${nm('Not sure')} (certificates only).</li>
      <li>Esc closes a window that opened over the page.</li>
      <li>On Home, Enter starts today’s session.</li>
    </ul>
    <h3>The answer</h3>
    <p>A sheet comes up at the bottom: right or wrong, the answer, and when the card comes back (“Next review in …”). Right and wrong are said in words and marked with a tick or a cross, never by colour alone. Press ${nm('Continue')}.</p>
    <p>Nothing comes to mind? ${nm("I don't know")} shows the answer. It counts as a wrong answer, which is better for you than a lucky guess.</p>
    <p>A card you missed comes back later in the same session, marked ${nm('once more')}, until you get it right. A new card also comes back once later in the session, one step harder, marked ${nm('practice')}: that second look does not change when it is next due.</p>
    <h3>Sure or not sure</h3>
    <p>With a certificate’s choice questions you can tap ${nm('Sure')} or ${nm('Not sure')} before you answer. It is optional. A right answer you were not sure of counts as a guess, so the card comes back sooner. A wrong answer you were sure of goes on the ${nm('Sure, but wrong')} list on Progress until you have answered it right ${N.sureLeft} times at its reviews. The switch is ${nm('Sure or not sure')} in Settings.</p>
    <h3>Show the reason</h3>
    <p>After a best-answer question, a wrong answer or a guess, one line first asks you to say to yourself why the answer is right and the tempting one is wrong. Then press ${nm('Show the reason')}. The setting is ${nm('Why, before the reason')}.</p>
    <h3>Questions before a new unit</h3>
    <p>Before a certificate unit you have not started, a few of its own questions may come first, with no teaching, once. Nothing is marked. ${nm('Start')} or ${nm('Skip')}. The setting is ${nm('Questions before a new unit')}.</p>
    <h3>Undo a slip</h3>
    <p>Pressed the wrong answer by accident? ${nm('Undo this answer')}, under the answer, takes it back and asks the same question again. It works on the last answer only, once per card a day, and only in a study session (not in tests, placement tests, games or a listening conversation). The answer you give again counts as a normal answer. Progress shows how often you have used it.</p>
    <h3>A card you believe is wrong</h3>
    <ol class="help-list">
      <li>Under its marked answer, press ${nm('Set this card aside')}.</li>
      <li>Under “Why?”, write a short note if you like (the answer looks wrong, a typo…).</li>
      <li>Press ${nm('Set aside')}.</li>
    </ol>
    <p>The card is not asked or counted anywhere until you bring it back, and it keeps its progress. The answer you had already given still counts. To bring it back: ${nm('Progress')}, ${nm('Cards set aside')}, ${nm('Bring back')}; or ${nm('Bring back')} beside it on its unit’s page.</p>
    <h3>Stopping half way</h3>
    <p>${nm('Leave')}, at the top, ends the session. Your answers so far are kept.</p>`)}

  ${sec('help-schedule', 'When a card comes back', `
    <p>Every card has its own next date. A right answer sends the card further away: days, then weeks, then months. A miss brings it back soon. The dates are worked out from how you have answered that card, so that it comes back about when you would start to forget it. ${nm('Target recall')} in Settings says how sure you want to be of remembering a card when it comes back; higher means more reviews.</p>
    <p>Do not try to outguess it. Answer honestly, press ${nm("I don't know")} rather than guess, and study a little every day: a short session each day does more than a long one now and then.</p>`)}

  ${sec('help-languages', 'Languages', `
    <p>Each language is one course, from its first words to C1. The levels follow on by themselves: only the level you are on adds new cards. A placement test at the start finds your level; you can take it again from the ${nm('Library')} (${nm('Placement test')}).</p>
    <h3>Add-ons</h3>
    <p>In the Library, under ${nm('Add-ons')}, each language has ${nm('Conversations')}, ${nm('Picture lessons')}, ${nm('Listening')} and ${nm('Swearing & slang')}, switched on and off there. Swearing & slang is never switched on for you.</p>
    <p><b>Conversations</b>: read a new one through aloud, both parts (${nm('I have read it')}), then play your part a line at a time: first by arranging the words, later from memory. Say every line aloud. A conversation unit opens after the course unit it builds on; ${nm('Start anyway')} opens it early.</p>
    <p><b>Picture lessons</b>: drag each word to its numbered slot beside the painting. Later you tap the place a word names, and then type the word for a lit place.</p>
    <p><b>Listening</b>: you hear a conversation before you read it, answer a few questions, then read the text. A conversation opens once you have met ${N.listenGate}% of its words, and ${N.listenNew} new ones come a day. After it, ${nm('What made it hard?')} gives you a short exercise for what went wrong. It needs a voice for the language on this computer.</p>
    <h3>Voices</h3>
    <p>${A} speaks only with voices installed on this computer, so nothing you study is sent anywhere. To add one:</p>
    <ol class="help-list"><li>${ESC(WINDOWS_HINT)} Windows downloads the voice, so this needs the internet.</li>
      <li>Restart the browser.</li>
      <li>On ${nm('Progress')}, under ${nm('Settings')}, ${nm('Voices')} lists each language you study with the voice found, or “none installed”. Press ${nm('Hear it')}.</li></ol>
    <p>With no voice for a language, nothing is spoken in it: listening exercises become typing ones, and the Listening add-on offers ${nm('Read the next conversation instead')}. ${nm('Spoken audio')} in Settings turns all speech off.</p>
    <h3>Typing</h3>
    <ul class="help-list">
      <li>French and Spanish: the accent buttons under the box type the letters a keyboard lacks. A missing accent is accepted and pointed out.</li>
      <li>Mandarin: characters, or pinyin with tone marks or tone numbers (ni3 hao3). A wrong tone is wrong; a missing one is pointed out.</li>
      <li>Japanese: kana, or rōmaji typed as the kana are written (gakkou), without long-vowel marks.</li>
      <li>Korean: Hangul, or the romanisation shown with the word.</li>
      <li>Spaces do not matter in Chinese, Japanese and Korean. To type the script itself you need that language’s keyboard in Windows; romanisation always works.</li>
    </ul>
    <h3>Characters and the writing pad</h3>
    <p>A character you know well is sometimes asked written, stroke by stroke. ${nm('Outline')} and ${nm('Show me')} help, but then the answer counts as only just right. ${nm('I wrote it on paper')} lets you say yourself: ${nm('I wrote it right')} or ${nm('I got it wrong')}. ${nm('Handwriting')} in Settings turns it off.</p>
    <h3>Read</h3>
    <ul class="help-list">
      <li>${nm('Read')} has a starter shelf of stories and poems, easiest first, and your own books.</li>
      <li>To add a book: under ${nm('Add a book')}, choose the ${nm('Language of the book')}, then ${nm('Choose a file')}: plain text, EPUB or PDF (Markdown and HTML too). A book opens where you left it.</li>
      <li>Tap a word for its meaning. ${nm('Save word')} keeps it, with its sentence, in ${nm('My words')}; ${nm('Add to my studies')} there makes your saved words a course. Deleting a word from My words deletes its progress too.</li>
      <li>With the keyboard: Tab to the text, the arrow keys move from word to word, Enter looks one up.</li>
      <li>${nm('Search this book')}, then ${nm('Next')} and ${nm('Previous')}. The two A buttons beside it make the text smaller or larger.</li>
      <li>${nm('Dictionary')} looks up a word either way. Type a whole sentence in the language and it is shown word by word, each word with its first meaning: that is not a translation (the app has no translator), but it shows what each word is.</li>
    </ul>
    <h3>Play</h3>
    <p>${nm('Play')} has short games on what you already know: ${nm('Rematch')}, ${nm('Near misses')}, ${nm('Quick recall')}, ${nm('Flash and type')}, and for certificates ${nm('Subnet and port runs')}. A game never changes when a card comes back.</p>
    <p>For a language, also ${nm('Put a conversation back into …')} (a conversation you have studied, shown in English a line at a time: type it in the language and compare) and ${nm('Review by ear')} (hear a cue, say the answer aloud in the silence, then hear it). On a unit’s page, ${nm('Put it back into …')} starts the first one for that conversation. Neither is marked or scheduled.</p>
    <p>The ${nm('Tests')} page has ${nm('Language drills')}: ${nm('Verbs')} and ${nm('Numbers')}, made fresh each time, with the rule shown.</p>`)}

  ${sec('help-certs', 'Certificates', `
    <p>A certificate course is a path of units. A new unit starts with its notes; then come its questions. Some questions ask you to choose several answers, or to put steps in order. A best-answer question has options that may all be reasonable: choose the best one; afterwards each option gets its own reason.</p>
    <p>Hands-on questions: fill in a table, pick lines of a log, match pairs, or type commands at a terminal. Each part is marked; the question is right only when every part is.</p>
    <h3>Tests</h3>
    <p>On ${nm('Tests')}: ${nm('Quick test')}, or ${nm('Full mock')} at the exam’s length. A test is timed, with no feedback until the end. The pass mark is ${N.passMark}%, set above the real exam’s, and the questions are harder, so that a pass here means something.</p>
    <p>A full mock asks how it runs: ${nm('Go back and flag')} (as on CompTIA’s exams) or ${nm('Forward only')} (as on ISC2’s: each answer is final when you go on). In the first, ${nm('Flag for review')} marks a question to look at before you ${nm('Submit test')}.</p>
    <p>After a test, ${nm('Review every question')} shows each one as it was asked, with your answer and the reasons. Past tests open again from the test’s details.</p>
    <h3>Ready for the real exam</h3>
    <p>Each certificate has a list of ticks in its details on Tests. Each means what it says:</p>
    <ul class="help-list">
      <li>${nm('Met every item in the course')}.</li>
      <li>${nm('Memory strength at 85% or better over the whole course')}: an item not met yet counts as nothing.</li>
      <li>${nmp('Last three mock exams all', `${N.passMark}% or better`)}.</li>
      <li>${nm('Passed a full-length mock')}.</li>
    </ul>
    <h3>Your exam date</h3>
    <p>In a certificate’s details on Tests: ${nm('Your exam date')}, then ${nm('Set the date')}. The course then says how many new items a day meet everything ${N.margin} days before the exam, and whether your pace does.</p>
    <p>From ${N.finalDays} days before, ${nm('Start the final week')} is offered: no new items for that course, only your reviews and ${nm('Practise your weakest domains')}. On the day before the exam and the day itself, at most ${N.light} of that course’s reviews are asked in the whole day; the rest keep their dates and come back after the exam.</p>
    <h3>Drills, tables and acronyms</h3>
    <p>Under ${nm('Drills')} on Tests: ${nm('Subnetting')} and ${nm('Ports and protocols')}, fresh questions with the working shown; ${nm('Write the subnet chart')} and ${nm('Write the port table')} from a blank grid; and CompTIA’s acronym lists under ${nm('Acronyms')}. None of it is scheduled.</p>
    <h3>Things easy to mix up</h3>
    <p>${nm('Contrast sets')} (in the Library, and “Often confused with” on a unit’s page, with ${nm('Compare them')}) asks items that are easy to mix up side by side. It is practice: nothing is rescheduled.</p>
    <h3>Recall from a blank page</h3>
    <p>Once you have met most of a unit, its page offers ${nm('Recall this unit from a blank page')}: write what you remember, then tick its key points. What you write never leaves the page, and a reload clears it. Both of these can be switched off in Settings.</p>
    <h3>Sure, but wrong</h3>
    <p>Questions you marked ${nm('Sure')} and got wrong are listed on Progress under ${nm('Sure, but wrong')}: the ones most worth another look. ${nm('Practise these')} starts a run of exactly those.</p>
    <h3>Which exam each course follows</h3>
    ${examList}
    <p>The course’s description in the Library says more, such as when a new version of the exam starts. ${A} cannot update itself: before you book, check the exam’s official page for changes.</p>`)}

  ${sec('help-finding', 'Finding things', `
    <p><b>Search</b>: at the top of the ${nm('Library')}, ${nm('Search your courses')} finds any item by word, meaning, term or words of a question. Press / on Home, the Library, Tests or Progress to go straight there.</p>
    <p><b>The Library</b> lists your courses, then ${nm('More courses')}. A course’s units are listed under it; open one to see its page. If you know a unit already, ${nm('Test out of this unit')} on its page asks a few questions with nothing shown first: pass, and its new cards are skipped (each comes back once for a check); it can be any unit, in any order. There you also find ${nm('Learn 5 more today')}, ${nm('Placement test')} and ${nm('Stop studying')} (your progress is kept, and you can start again any time).</p>
    <p><b>A unit’s page</b> has the unit’s notes and every item in it. A dot shows each one: new, learning, known or mastered. The percentage is the chance you would recall it right now.</p>
    <p><b>Progress</b> counts in three words, each meaning one thing everywhere:</p>
    <ul class="help-list">
      <li><b>learned</b>: met at least once;</li>
      <li><b>known</b>: right in ${N.known} or more sessions;</li>
      <li><b>mastered</b>: remembered well enough to hold for ${N.mastered} days or more (${nm('mastered (3+ weeks stable)')}).</li>
    </ul>
    <p>Progress also has a calendar of your study (${nm('The last 17 weeks')}), ${nm('Reviews coming due')}, the cards set aside, and Settings.</p>
    <p><b>Mistakes</b>: everything you answer wrong, in a session or a test, stays on one list until you put it right. Home offers ${nm('Put right')} them; Progress and Tests have ${nm('Work through them')}.</p>`)}

  ${sec('help-backups', 'Your progress file and backups', `
    <p>Everything you have studied is in one file, your progress file, on this computer. With the Windows download it is <span class="folder">nereid_state.json</span>, in the folder <span class="folder">%LOCALAPPDATA%\\Nereid</span> (paste that into File Explorer’s address bar). When it starts, the black window says where: “Your progress is kept in …”.</p>
    ${where}
    <p>Beside it: <span class="folder">nereid_state.json.bak</span>, a copy made at most once a day; the folder <span class="folder">nereid_state.json.backups</span> with the dated copies; <span class="folder">nereid_state.json.books</span> with your books; and <span class="folder">nereid_state.json.cache</span>, which only helps ${A} start quickly and is safe to delete.</p>
    <h3>The copies it makes by itself</h3>
    <p>${A} keeps a copy of your progress for each of the last ${N.keepDaily} days, ${N.keepWeekly} weeks and ${N.keepMonthly} months in which it was used, and, before each restore, the progress it replaced (the last ${N.keepRestores}). If the progress file is damaged or missing, ${A} starts from the newest copy and says so.</p>
    <h3>Download and restore</h3>
    <p>On ${nm('Progress')}, under ${nm('Settings')}, ${nm('Backup')}: ${nm('Download backup')} saves all your progress as one file, without your books. ${nm('Restore')} replaces everything with what is in a backup file, or any of the dated copies; what you had is kept first. On the very first screen, ${nm('Restore a backup')} does the same.</p>
    <h3>Once a week, off this computer</h3>
    <p>The copies above are on the same disk as your progress, so a lost or broken laptop takes them too. Once a week:</p>
    <ol class="help-list"><li>Close the black window.</li>
      <li>Copy the whole <span class="folder">%LOCALAPPDATA%\\Nereid</span> folder to a USB stick, into a folder named for the date.</li>
      <li>Keep the last few weeks.</li></ol>
    <h3>Moving to another computer</h3>
    <p>Unzip the download there and, before its first start, copy your Nereid folder into <span class="folder">%LOCALAPPDATA%</span> on that computer. Or start it, choose any course, then ${nm('Restore')} on Progress with a backup file. Install the voices there too. The look and the voices you chose are kept by the browser, so choose them again.</p>`)}

  ${sec('help-trouble', 'When something goes wrong', `
    ${sub('help-stopped', toTitle('help-stopped'))}
    <p><b>You see</b>: “${A} is not running”. <b>It means</b>: the program has stopped; its black window was closed, or the computer was restarted. This page only shows it.</p>
    <p><b>Do</b>: double-click “Start ${A}” in its folder and wait for the black window, then ${nm('Try again')}. Your answers up to then are saved. While you study, leave the black window open; you can minimise it.</p>
    ${sub('help-twice', toTitle('help-twice'))}
    <p>Starting it a second time does no harm: the new window says it is already running, opens it in the browser and closes. If the black window says another program is using its port, restart the computer and start it again.</p>
    ${sub('help-date', toTitle('help-date'))}
    <p><b>You see</b>: ${nm('Check the date')} on Home. <b>It means</b>: the computer’s date does not fit your answers: it is earlier than your last answers, or months later. Cards are scheduled by the date, so until this is settled you can study, but answers are only checked: nothing is rescheduled and the day is not counted.</p>
    <p><b>Do</b>: if the date is wrong, put it right in Windows (Settings, Time &amp; language, Date &amp; time) and come back. If it is right (you were away that long), press ${nm('The date is right')}.</p>
    ${sub('help-unsaved', toTitle('help-unsaved'))}
    <p><b>You see</b>: ${nm('Your progress is not being saved.')} <b>Do</b>: keep ${A} open, since nothing is lost while it is, and do what the notice says: free some disk space, or, if it says the file is marked read-only, open the file’s Properties and clear Read-only. The notice goes away by itself once a save works.</p>
    <p><b>You see</b>: ${nm('About your saved progress.')} <b>It means</b>: at the start the progress file was damaged or missing and was restored from a copy; the notice says from which. Read it, then ${nm('I have read this')}.</p>
    ${sub('help-wrong', toTitle('help-wrong'))}
    <p>The courses cannot be corrected from here. Set the card aside (see ${see('help-session')}) with a note of what looks wrong. On Progress, ${nm('Cards set aside')}, ${nm('Copy the list')} copies them all, with your notes, as plain text for whoever looks after the courses.</p>
    ${sub('help-sound', toTitle('help-sound'))}
    <p>Check that ${nm('Spoken audio')} is on in Settings and that the computer’s sound is up. Then look at ${nm('Voices')}: a language with “none installed” needs a voice (see ${see('help-languages')}). After installing one, restart the browser.</p>
    ${sub('help-book', toTitle('help-book'))}
    <ul class="help-list">
      <li>A scanned PDF is pictures of pages, with no text to read: look for the book as plain text, EPUB, or a PDF made from text.</li>
      <li>A file that is damaged or copy-protected cannot be read.</li>
      <li>The shelf holds ${N.books} books and ${N.bookMb} MB of text: delete a book first.</li>
    </ul>
    ${sub('help-test', toTitle('help-test'))}
    <p>A forward-only mock left by a reload or a closed tab can be continued on Tests: ${nm('Continue the test you left')}, with the time it had left. An ordinary test left that way is not marked and nothing is recorded: start it again.</p>
    ${sub('help-cleared', toTitle('help-cleared'))}
    <p>Your progress is not in the browser, so clearing the browser’s data never touches it. What goes are the choices kept by the browser: the look (Day or Night), the voices you chose, the text size, your drill and game choices, and the note of when you last downloaded a backup. Choose them again.</p>
    ${sub('help-tabs', toTitle('help-tabs'))}
    <p>Use one tab. A card answered in one tab and then again in another is checked in the second but not rescheduled twice: it says “Already reviewed in another session”.</p>
    ${sub('help-sleep', toTitle('help-sleep'))}
    <p>Carry on where you were: the session is still there. If the computer was restarted meanwhile, start ${A} again and answer again; the session goes on. A page left open overnight shows today’s numbers when you come back to it.</p>`)}

  ${sec('help-limits', 'What the app does not do', `
    <ul class="help-list">
      <li>It needs no internet and no account, and sends nothing anywhere. It runs on this computer only.</li>
      <li>It never listens: no microphone is used. When it asks you to say something aloud, nobody checks it but you.</li>
      <li>It cannot update itself or its courses, and it cannot correct a card.</li>
      <li>The courses were written and checked carefully, but a card can still be wrong. Trust a good dictionary, or the exam’s official objectives, over a card; then set the card aside.</li>
    </ul>`)}
</div>`;
}

// Go to a part of the page: the address changes (Back returns to where you were), the heading takes the focus.
function jump(id, push) {
  const el = document.getElementById(id); if (!el) return;
  if (push) history.pushState({}, '', id === 'help-top' ? '/help' : `/help#${id}`);
  const h = el.matches('h1, h2, h3') ? el : el.querySelector('h2');
  el.scrollIntoView({ block: 'start' });
  if (h) h.focus({ preventScroll: true });
}

// ``ctx``: { view, app() (the app's name), ov() (the overview, or null when the program is not running) }.
export function renderHelp(ctx) {
  const { view } = ctx;
  view.innerHTML = page(ctx.app(), ctx.ov());
  view.querySelector('.help').addEventListener('click', (e) => {
    const a = e.target.closest('a[href^="#"]'); if (!a) return;
    e.preventDefault(); jump(a.getAttribute('href').slice(1), true);
  });
  const id = decodeURIComponent(location.hash.slice(1));
  if (id && document.getElementById(id)) requestAnimationFrame(() => jump(id, false));
  else { window.scrollTo(0, 0); view.querySelector('#help-top').focus({ preventScroll: true }); }
}
