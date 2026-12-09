document.querySelectorAll('.rule-order').forEach(container => {
  const table = container.querySelector('table');
  if (!table) return;
  const body = table.tBodies[0];
  const defaults = [...body.rows];
  const ids = defaults.map((row, i) => row.querySelector("[data-rule-id]")?.dataset.ruleId || String(i));
  const signs = defaults.map(row => row.cells[row.cells.length - 1].textContent.trim());
  const zero = defaults[signs.indexOf('0')];
  const storageKey = `agentmem.${container.dataset.task}.rule-distance.v2`;
  const status = container.querySelector('.sort-status');
  let active = null;
  const announce = text => { status.textContent = text; };
  function refresh(save = true) {
    [...body.rows].forEach((row, index) => {
      const delta = [...body.rows].indexOf(zero) - index;
      row.querySelector('.rank').textContent = delta > 0 ? `+${delta}` : String(delta);
      row.querySelector('.drag-handle').setAttribute('aria-label', `第 ${index + 1} 条规则：拖动排序，或用上下方向键移动`);
    });
    if (save) {
      try {
        localStorage.setItem(storageKey, JSON.stringify([...body.rows].map(r => r.dataset.ruleId)));
        announce('排序已保存到当前浏览器。');
      } catch (_) { announce('当前预览无法保存；排序在本次页面打开期间有效。'); }
    }
  }
  const heading = document.createElement('th');
  heading.textContent = '位置'; heading.scope = 'col';
  table.tHead.rows[0].prepend(heading);
  defaults.forEach((row, index) => {
    row.dataset.ruleId = ids[index];
    row.dataset.sign = signs[index];
    if (row === zero) row.classList.add('zero-rule');
    const cell = row.insertCell(0); cell.className = 'sort-cell';
    const rank = document.createElement('span'); rank.className = 'rank';
    const handle = document.createElement('button');
    handle.type = 'button'; handle.className = 'drag-handle'; handle.textContent = '⠿';
    cell.append(rank, handle);
    if (row === zero) { handle.disabled = true; handle.tabIndex = -1; }
    handle.addEventListener('keydown', event => {
      if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
      event.preventDefault();
      const neighbor = event.key === 'ArrowUp' ? row.previousElementSibling : row.nextElementSibling;
      if (!neighbor || neighbor.dataset.sign !== row.dataset.sign || row === zero) return;
      if (event.key === 'ArrowUp') body.insertBefore(row, neighbor);
      else body.insertBefore(neighbor, row);
      handle.focus(); refresh();
    });
    handle.addEventListener('pointerdown', event => {
      if (event.button !== 0 || active || row === zero) return;
      event.preventDefault(); handle.focus();
      active = {row, handle, pointerId: event.pointerId, original: [...body.rows]};
      row.classList.add('sorting');
      announce('拖动到目标位置后松开；Esc 取消。');
    });
  });
  function finish(cancel = false) {
    if (!active) return;
    if (cancel) active.original.forEach(row => body.append(row));
    active.row.classList.remove('sorting');
    const handle = active.handle; active = null;
    refresh(!cancel); handle.focus({preventScroll: true});
    if (cancel) announce('已取消拖动。');
  }
  document.addEventListener('pointermove', event => {
    if (!active || event.pointerId !== active.pointerId) return;
    event.preventDefault();
    const target = document.elementFromPoint(event.clientX, event.clientY)?.closest('tr');
    if (!target || target.parentNode !== body || target === active.row || target.dataset.sign !== active.row.dataset.sign) return;
    const rows = [...body.rows];
    if (rows.indexOf(active.row) < rows.indexOf(target)) body.insertBefore(active.row, target.nextSibling);
    else body.insertBefore(active.row, target);
    refresh(false);
  }, {passive: false});
  document.addEventListener('pointerup', event => {
    if (active && event.pointerId === active.pointerId) finish();
  });
  document.addEventListener('pointercancel', () => finish(true));
  document.addEventListener('keydown', event => {
    if (active && event.key === 'Escape') { event.preventDefault(); finish(true); }
  });
  window.addEventListener('blur', () => finish(true));
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (Array.isArray(saved) && new Set(saved).size === saved.length && saved.every(id => ids.includes(id))) {
      // Keep prior relative order within each sign; place new rules after that group.
      const prior = saved.map(id => defaults[ids.indexOf(id)]);
      const added = defaults.filter(row => !prior.includes(row));
      ['+', '0', '−'].forEach(sign => [...prior, ...added].filter(row => row.dataset.sign === sign).forEach(row => body.append(row)));
      announce('已恢复上次排序；新增规则已加入对应方向。');
    }
  } catch (_) { announce('当前预览不支持保存；仍可拖动排序。'); }
  refresh(false);
  container.querySelector('.reset-rule-order').addEventListener('click', () => {
    finish(true); defaults.forEach(row => body.append(row)); refresh();
  });
});
