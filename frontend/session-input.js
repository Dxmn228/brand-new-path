const moscowDateTime = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/Moscow', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});

export function moscowSessionInput(value) {
    const parts = Object.fromEntries(moscowDateTime.formatToParts(new Date(value)).map(({ type, value }) => [type, value]));
    return parts.year + '-' + parts.month + '-' + parts.day + 'T' + parts.hour + ':' + parts.minute + ':' + parts.second;
}

export function limitSessionStart(input) {
    const seconds = Number(input.step) === 1;
    const unit = seconds ? 1000 : 60_000;
    const updateMinimum = () => {
        const nextStart = (Math.floor(Date.now() / unit) + 1) * unit;
        input.min = moscowSessionInput(nextStart).slice(0, seconds ? 19 : 16);
    };
    input.addEventListener('focus', updateMinimum);
    updateMinimum();
}
