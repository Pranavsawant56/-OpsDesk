import {defineConfig} from '@playwright/test'
export default defineConfig({
 testDir:'./tests/browser',use:{baseURL:'http://localhost:5174'},
 webServer:{command:'npm run dev -- --port 5174',url:'http://localhost:5174',env:{OPSDESK_E2E:'1'}}
})
