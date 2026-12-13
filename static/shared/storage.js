// 任务只保存在当前标签页。浏览器限制存储时仍允许继续使用页面。
export function readRecords(key) {
  try {
    const records = JSON.parse(sessionStorage.getItem(key));
    return Array.isArray(records) ? records : [];
  } catch {
    return [];
  }
}

export function saveRecords(key, records) {
  try {
    if (records.length) sessionStorage.setItem(key, JSON.stringify(records));
    else sessionStorage.removeItem(key);
  } catch {
    // 容量不足或禁用存储时，任务仍在内存中跟踪。
  }
}
