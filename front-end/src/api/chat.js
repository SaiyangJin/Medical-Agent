export async function* getStreamChatApi(question, threadId, signal, endpoint, sessionId = "") {
    const token = localStorage.getItem("token");
    const res = await fetch(endpoint, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
            question,
            thread_id: threadId,
            session_id: sessionId,
        }),
        signal,
    });

    if (res.status === 401) {
        localStorage.removeItem("token");
        window.location.reload();
        throw new Error("未登录");
    }
    if (!res.ok || !res.body) {
        throw new Error(`HTTP ${res.status}`);
    }

    const textDecoder = new TextDecoder();
    const reader = res.body.getReader();
    let buffer = "";

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += textDecoder.decode(value, { stream: true });
        buffer = buffer.replace(/\r\n/g, "\n");

        let idx;
        while ((idx = buffer.indexOf("\n\n")) !== -1) {
            const raw = buffer.slice(0, idx);
            buffer = buffer.slice(idx + 2);
            if (raw.trim()) {
                yield parseOneMessage(raw);
            }
        }
    }
    if (buffer.trim()) yield parseOneMessage(buffer);
}

const parseOneMessage = (message) => {
    const dataLines = [];
    let event = "token";

    for (let chunk of message.split("\n")) {
        if (chunk.endsWith("\r")) chunk = chunk.slice(0, -1);
        if (chunk.startsWith("data:")) {
            dataLines.push(chunk.slice(5).replace(/^ /, ""));
        } else if (chunk.startsWith("event:")) {
            event = chunk.slice(6).trim();
        }
    }
    return { event, data: dataLines.join("\n") };
};
