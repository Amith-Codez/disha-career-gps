/**
 * Client-side RFC 5545 .ics calendar generator for weekly Disha tasks.
 */

function pad2(value) {
  return String(value).padStart(2, "0");
}

function formatIcsDate(dateObj) {
  const year = dateObj.getFullYear();
  const month = pad2(dateObj.getMonth() + 1);
  const day = pad2(dateObj.getDate());
  const hour = pad2(dateObj.getHours());
  const minute = pad2(dateObj.getMinutes());
  return `${year}${month}${day}T${hour}${minute}00`;
}

function escapeIcsText(value) {
  return String(value)
    .replaceAll("\\", "\\\\")
    .replaceAll(";", "\\;")
    .replaceAll(",", "\\,")
    .replaceAll("\n", "\\n");
}

export function buildWeeklyIcs({ routeTitle, milestoneTitle, weekNumber, tasks, startDate }) {
  const base = startDate ? new Date(`${startDate}T17:00:00`) : new Date();
  if (Number.isNaN(base.getTime())) {
    base.setTime(Date.now());
  }
  base.setDate(base.getDate() + (Math.max(1, weekNumber) - 1) * 7);
  base.setHours(17, 0, 0, 0);

  const stamp = `${formatIcsDate(new Date())}Z`;
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Disha Career GPS//Telangana Class 10//EN",
    "CALSCALE:GREGORIAN",
  ];

  tasks.forEach((task, index) => {
    const start = new Date(base);
    start.setDate(base.getDate() + index);
    const end = new Date(start.getTime() + task.minutes * 60 * 1000);
    lines.push(
      "BEGIN:VEVENT",
      `UID:disha-w${weekNumber}-t${index}-${start.getTime()}@disha.local`,
      `DTSTAMP:${stamp}`,
      `DTSTART:${formatIcsDate(start)}`,
      `DTEND:${formatIcsDate(end)}`,
      `SUMMARY:${escapeIcsText(`Disha: ${task.title}`)}`,
      `DESCRIPTION:${escapeIcsText(`${routeTitle} — ${milestoneTitle}: ${task.detail}`)}`,
      "END:VEVENT",
    );
  });

  lines.push("END:VCALENDAR");
  return `${lines.join("\r\n")}\r\n`;
}

