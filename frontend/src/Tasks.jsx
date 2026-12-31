import { CalendarDays, Check, Pencil, User } from 'lucide-react';
import { DeleteButton } from './Interface';
import { statuses } from './statuses';

export function Overview({ title, todos, partial }) {
  const counts = Object.fromEntries(Object.keys(statuses).map(key => [key, todos.filter(t => t.status === key).length]));
  const done = counts.completed;
  const percent = todos.length ? Math.round(done / todos.length * 100) : 0;
  const today = new Date().toLocaleDateString('vi-VN', {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
  });

  return (
    <section className="overview" aria-label="Tiến độ">
      <div className="banner">
        <div className="date"><CalendarDays size={15} />{today}</div>
        <h1>{title}</h1>
        <div className="progress">
          <span>{done}/{todos.length} việc {partial ? 'đang hiển thị ' : ''}đã xong</span>
          <strong>{percent}%</strong>
          <progress value={percent} max="100" aria-label="Tỷ lệ hoàn thành" />
        </div>
      </div>
      <div className="stats">
        {Object.entries(statuses).map(([key, label]) => (
          <div key={key} className={key}><i className="dot" />{label}<b>{counts[key]}</b></div>
        ))}
      </div>
    </section>
  );
}

export function Task({ todo, project, locked, onEdit, onToggle, onDelete, busy }) {
  const completed = todo.status === 'completed';
  const owner = project?.members.find(member => member.id === todo.user_id);
  const deadline = todo.deadline && new Date(todo.deadline).toLocaleString('vi-VN', {
    hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric',
  });

  return (
    <article className={'task ' + todo.status}>
      <button className="toggle" role="checkbox" aria-checked={completed} disabled={busy}
        aria-label={'Hoàn thành ' + todo.title} title={completed ? 'Đánh dấu chưa làm' : 'Đánh dấu hoàn thành'}
        onClick={() => onToggle(todo)}>
        <span>{completed && <Check size={14} strokeWidth={3} />}</span>
      </button>
      <div className="task-text">
        <button className="task-title" disabled={busy} onClick={() => onEdit(todo)}>{todo.title}</button>
        {todo.description && <p>{todo.description}</p>}
        <div className="meta">
          <span className="badge"><i className="dot" />{statuses[todo.status]}</span>
          {deadline && <time dateTime={todo.deadline}><CalendarDays size={13} />{deadline}</time>}
          {project && <span><User size={13} />{owner?.email || 'Thành viên'}{locked && ' · Được giao'}</span>}
        </div>
      </div>
      <div className="task-actions">
        <button className="icon" title="Sửa công việc" aria-label="Sửa công việc" disabled={busy}
          onClick={() => onEdit(todo)}><Pencil size={16} /></button>
        {!locked && <DeleteButton label="Xóa công việc" message={'Bạn sẽ xóa vĩnh viễn “' + todo.title + '”.'}
          disabled={busy} onConfirm={() => onDelete(todo.id)} />}
      </div>
    </article>
  );
}
