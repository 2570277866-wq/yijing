const app = getApp();

Page({
    data: {
        code: '',
        inputCode: '',
        loading: false,
        loaded: false,
        paid: false,
        status: '',
        sections: [],
        progress: [],
        msg: '',
    },

    onLoad(opt) {
        if (opt && opt.code) {
            this.setData({ code: opt.code, inputCode: opt.code });
            this.query();
        }
    },

    onInput(e) {
        this.setData({ inputCode: e.detail.value });
    },

    doQuery() {
        const c = (this.data.inputCode || '').trim();
        if (!c) {
            wx.showToast({ title: '请输入查询码', icon: 'none' });
            return;
        }
        this.setData({ code: c });
        this.query();
    },

    query() {
        if (this.data.loading) return;
        this.setData({ loading: true });
        wx.request({
            url: app.apiUrl('/api/result', 'code=' + this.data.code),
            success: (res) => {
                const b = res.data || {};
                if (b.ok) {
                    this.setData({
                        loaded: true,
                        paid: !!b.paid,
                        status: b.status || '',
                        sections: b.sections || [],
                        progress: b.progress || [],
                        msg: b.message || '',
                    });
                } else {
                    wx.showToast({ title: b.err || '查询失败', icon: 'none' });
                }
            },
            fail: () => wx.showToast({ title: '网络连接失败', icon: 'none' }),
            complete: () => this.setData({ loading: false }),
        });
    },

    copyCode() {
        wx.setClipboardData({ data: this.data.code });
    },
});
