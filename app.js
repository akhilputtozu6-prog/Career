const taskList = document.querySelector('#task-list');
const modal = document.querySelector('#modal');
const modalTitle = document.querySelector('#modal-title');
const modalCopy = document.querySelector('#modal-copy');
const tutorInput = document.querySelector('#tutor-input');
const tutorAnswer = document.querySelector('#tutor-answer');

async function loadDashboard() {
  try {
    const response = await fetch('/api/dashboard');
    const data = await response.json();
    renderTasks(data.tasks);
    document.querySelector('#task-count').textContent = data.tasks.filter(task => !task.done).length;
    document.querySelector('#today-label').textContent = new Date(`${data.today}T12:00:00`).toLocaleDateString(undefined, {weekday: 'long', month: 'long', day: 'numeric', year: 'numeric'});
    document.querySelector('#focus-value').textContent = `${Math.floor(data.stats.focus_minutes / 60)}h ${data.stats.focus_minutes % 60}m`;
    document.querySelector('#streak-value').textContent = `${data.stats.streak} days`;
    document.querySelector('#weekly-value').textContent = `${data.stats.weekly_progress}%`;
    document.querySelector('#focus-progress').style.width = `${Math.round(data.stats.focus_minutes / data.stats.focus_goal * 100)}%`;
  } catch (error) {
    taskList.innerHTML = '<p class="task-meta">Could not connect to StudyOS API.</p>';
  }
}

function renderTasks(tasks) {
  taskList.innerHTML = tasks.map(task => `
    <div class="task-row ${task.done ? 'done' : ''}" data-id="${task.id}">
      <button class="task-check ${task.done ? 'checked' : ''}" aria-label="Mark task complete">✓</button>
      <div class="task-info"><span class="task-title">${escapeHtml(task.title)}</span><span class="task-meta">${escapeHtml(task.meta)}</span></div>
      <span class="task-tag">${escapeHtml(task.tag)}</span>
    </div>`).join('');
  document.querySelectorAll('.task-check').forEach(button => button.addEventListener('click', async () => {
    button.classList.toggle('checked');
    const row = button.closest('.task-row');
    const done = button.classList.contains('checked');
    row.classList.toggle('done', done);
    await fetch(`/api/tasks/${row.dataset.id}`, {
      method: 'PATCH',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ done })
    });
  }));
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, character => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;'}[character]));
}

function openTutor(tool = 'tutor') {
  modal.classList.remove('hidden');
  tutorAnswer.classList.add('hidden');
  tutorInput.value = '';
  if (tool === 'quiz') {
    modalTitle.textContent = 'Build a quick quiz';
    modalCopy.textContent = 'Paste a topic or a few notes and I’ll shape them into practice questions.';
  } else if (tool === 'summarize') {
    modalTitle.textContent = 'Make a clear summary';
    modalCopy.textContent = 'Drop in your notes and I’ll pull out the ideas worth remembering.';
  } else {
    modalTitle.textContent = 'Ask your AI tutor';
    modalCopy.textContent = 'Bring me the confusing bit. We’ll turn it into a next step.';
  }
  tutorInput.focus();
}

document.querySelectorAll('[data-tool]').forEach(card => card.addEventListener('click', () => openTutor(card.dataset.tool)));
document.querySelector('#start-focus').addEventListener('click', () => {
  document.querySelector('#start-focus').innerHTML = '<span>●</span> Session active';
  document.querySelector('#start-focus').classList.add('active-session');
  window.setTimeout(async () => {
    await fetch('/api/focus', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ minutes: 25 }) });
    await loadDashboard();
    document.querySelector('#start-focus').innerHTML = '<span>✓</span> Focus logged';
  }, 1500);
});
document.querySelector('#suggest-focus').addEventListener('click', () => document.querySelector('#start-focus').click());
document.querySelector('#add-task-open').addEventListener('click', () => {
  const title = window.prompt('What is the next task?');
  if (!title) return;
  fetch('/api/tasks', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ title }) }).then(loadDashboard);
});
document.querySelector('#modal-close').addEventListener('click', () => modal.classList.add('hidden'));
document.querySelector('.modal-backdrop').addEventListener('click', () => modal.classList.add('hidden'));
document.querySelector('#tutor-submit').addEventListener('click', async () => {
  const question = tutorInput.value.trim();
  if (!question) { tutorInput.focus(); return; }
  const button = document.querySelector('#tutor-submit');
  button.textContent = 'Thinking...';
  const response = await fetch('/api/tutor', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ question }) });
  const data = await response.json();
  tutorAnswer.textContent = data.answer;
  tutorAnswer.classList.remove('hidden');
  button.innerHTML = 'Ask again <span>→</span>';
});
loadDashboard();
