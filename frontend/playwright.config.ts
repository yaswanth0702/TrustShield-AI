import {defineConfig} from '@playwright/test';
const baseURL=process.env.TEST_BASE_URL||'http://127.0.0.1:8080';
const url=new URL(baseURL);
if(url.protocol!=='http:'||!['localhost','127.0.0.1'].includes(url.hostname)||url.username||url.password)throw Error('Use a local preview URL only');
export default defineConfig({testDir:'./tests',workers:1,timeout:180000,expect:{timeout:15000},use:{baseURL,browserName:'chromium',trace:'off',screenshot:'off'},reporter:'list'});
