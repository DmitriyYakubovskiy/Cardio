const { expect, test } = require('playwright/test');

const errorText = 'Неверный email или пароль';

async function openAdminLogin(page) {
    await page.goto('/admin');
    await expect(page.getByRole('heading', { name: 'Вход', exact: true })).toBeVisible();
    await expect(page).toHaveURL(url => url.pathname.toLowerCase() === '/account/login' &&
        (url.searchParams.get('ReturnUrl') || url.searchParams.get('returnUrl')) === '/admin');
}

async function fillLogin(page, email, password) {
    await page.locator('#Email').fill(email);
    await page.locator('#Password').fill(password);
}

async function submitLogin(page, email, password) {
    await fillLogin(page, email, password);
    await page.getByRole('button', { name: 'Войти', exact: true }).click();
}

function testAccount(role) {
    const email = process.env[`CARDIO_UI_${role}_EMAIL`];
    const password = process.env[`CARDIO_UI_${role}_PASSWORD`];
    if (!email || !password) {
        throw new Error(`Укажите данные тестовой учётной записи ${role} в переменных окружения`);
    }
    return { email, password };
}

async function expectAdminDashboard(page) {
    await expect(page.getByRole('heading', { name: 'Очередь и разбор CDA', exact: true })).toBeVisible();
    await expect(page).toHaveURL(url => url.pathname.toLowerCase() === '/admin');
}

test('UI-01. Вход в админку с неверными данными', async ({ page }, testInfo) => {
    await test.step('Открыть админку и дождаться формы входа', () => openAdminLogin(page));
    await test.step('Ввести неверные данные', () => fillLogin(page, 'nonexistent@cardio-ui.invalid', 'Invalid-Ui-Password1!'));
    await test.step('Нажать «Войти»', () => page.getByRole('button', { name: 'Войти', exact: true }).click());
    await test.step('Проверить сообщение «Неверный email или пароль»', async () => {
        await expect(page.getByText(errorText, { exact: true })).toBeVisible();
        await expect(page).toHaveURL(url => url.pathname.toLowerCase() === '/account/login');
        await testInfo.attach('Сообщение об ошибке входа', { body: await page.screenshot(), contentType: 'image/png' });
    });
    await test.step('Повторный переход в админку снова приводит к форме входа', () => openAdminLogin(page));
});

test('UI-02. Вход в админку с данными тестового администратора', async ({ page }, testInfo) => {
    const admin = testAccount('ADMIN');
    await test.step('Открыть админку и дождаться формы входа', () => openAdminLogin(page));
    await test.step('Войти под тестовым администратором', () => submitLogin(page, admin.email, admin.password));
    await test.step('Проверить страницу «Очередь и разбор CDA»', async () => {
        await expectAdminDashboard(page);
        await testInfo.attach('Страница администратора', { body: await page.screenshot(), contentType: 'image/png' });
    });
});

test('UI-03. Отказ в доступе к админке без соответствующей роли', async ({ page }, testInfo) => {
    const researcher = testAccount('RESEARCHER');
    await test.step('Открыть админку и дождаться формы входа', () => openAdminLogin(page));
    await test.step('Войти под исследователем', () => submitLogin(page, researcher.email, researcher.password));
    await test.step('Проверить страницу «Нет доступа»', async () => {
        await expect(page.getByRole('heading', { name: 'Нет доступа', exact: true })).toBeVisible();
        await expect(page).toHaveURL(url => url.pathname.toLowerCase() === '/account/access-denied');
        await expect(page.getByRole('button', { name: 'Выйти', exact: true })).toBeVisible();
        await testInfo.attach('Отказ в доступе исследователю', { body: await page.screenshot(), contentType: 'image/png' });
    });
});

test('UI-04. Выход закрывает доступ к админке', async ({ page }, testInfo) => {
    const admin = testAccount('ADMIN');
    await test.step('Войти под администратором и открыть очередь', async () => {
        await openAdminLogin(page);
        await submitLogin(page, admin.email, admin.password);
        await expectAdminDashboard(page);
    });
    await test.step('Нажать «Выйти» и проверить форму входа', async () => {
        await page.getByRole('button', { name: 'Выйти', exact: true }).click();
        await expect(page).toHaveURL(url => url.pathname.toLowerCase() === '/account/login');
        await expect(page.getByRole('heading', { name: 'Вход', exact: true })).toBeVisible();
    });
    await test.step('Повторно открыть админку и проверить перенаправление', async () => {
        await openAdminLogin(page);
        await testInfo.attach('Форма входа после завершения сеанса', { body: await page.screenshot(), contentType: 'image/png' });
    });
});
