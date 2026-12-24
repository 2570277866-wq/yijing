App({
    globalData: {
        appName: '生辰文化参考',
        // 后端地址：云端部署（sites），需带 sharecode 访问凭证
        baseUrl: 'https://shengchen-reference.app.workbuddy.host',
        shareCode: 'C47SBCNIOW',
        lastOrder: null,   // {id, code, amount, plan}
    },

    /**
     * 拼接后端接口地址，自动带访问凭证
     * @param {string} path 如 '/api/client-order'
     * @param {string} query 如 'code=123456'（可选）
     */
    apiUrl(path, query) {
        let u = this.globalData.baseUrl + path;
        const parts = [];
        if (query) parts.push(query);
        if (this.globalData.shareCode) parts.push('sharecode=' + this.globalData.shareCode);
        if (parts.length) u += '?' + parts.join('&');
        return u;
    },
});
