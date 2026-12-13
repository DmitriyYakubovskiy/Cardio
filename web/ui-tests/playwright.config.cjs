const path = require('node:path');
const { defineConfig } = require('playwright/test');

const baseURL = new URL(process.env.CARDIO_UI_BASE_URL || 'http://127.0.0.1:18086');
if (!['127.0.0.1', 'localhost', '[::1]'].includes(baseURL.hostname)) {
    throw new Error('Для теста входа используйте локальный стенд');
}

const output = path.resolve(process.env.CARDIO_UI_OUTPUT || 'TestResults/ui-login');

module.exports = defineConfig({
    testMatch: 'admin-login.test.cjs',
    workers: 1,
    outputDir: path.join(output, 'test-artifacts'),
    reporter: [['list', { printSteps: true }], ['html', { open: 'never', outputFolder: path.join(output, 'report') }]],
    use: {
        baseURL: baseURL.href,
        channel: 'chrome',
        viewport: { width: 1152, height: 768 },
        trace: 'on',
    },
});
