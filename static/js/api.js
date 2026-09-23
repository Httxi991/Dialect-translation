export async function api(path, data) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 95000);
  try {
    const response = await fetch('/api/' + path, {
      method: data === undefined ? 'GET' : 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'X-Mufassih-Client': 'web'},
      body: data === undefined ? undefined : JSON.stringify(data), signal: controller.signal
    });
    let body;
    try {body = await response.json();} catch {throw new Error('تعذر قراءة استجابة الخادم. حاول مرة أخرى.');}
    if (!response.ok) throw new Error(body.error?.message || 'تعذر تنفيذ الطلب. حاول مجددًا.');
    return body;
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('استغرق الطلب وقتًا طويلًا. حاول مرة أخرى.');
    if (error instanceof TypeError) throw new Error('لا يوجد اتصال بالخادم. تحقق من الشبكة وتشغيل التطبيق.');
    throw error;
  } finally {clearTimeout(timer);}
}
