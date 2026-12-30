// @vitest-environment node
import viteConfig from '../vite.config';

// The backend's local admin page refuses anything carrying a forwarding header, and only that
// keeps a request from another machine, relayed by this proxy, from looking local (ADR-054).
describe('the dev and preview proxy', () => {
  it('says it is a proxy, and forwards only /api/', async () => {
    const config = await viteConfig({ mode: 'development', command: 'serve' });

    expect(config.server?.proxy).toEqual({ '^/api/': expect.objectContaining({ xfwd: true }) });
    // `vite preview` takes server.proxy unless it has its own.
    expect(config.preview?.proxy).toBeUndefined();
  });
});
