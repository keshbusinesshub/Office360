/* Where is the cursor? The last way to ask: Windows UI Automation (programs that draw their own cursor). */
#include <initguid.h>
#include <uiautomation.h>
static int uia_caret(LONG *x, LONG *y, LONG *h) {
    static IUIAutomation *u; IUIAutomationElement *e = 0; IUIAutomationTextPattern *t = 0; IUIAutomationTextRangeArray *a = 0; IUIAutomationTextRange *r = 0; SAFEARRAY *s = 0; int ok = 0, n = 0, moved = 0; double *d; LONG up = -1;
    if (!u && FAILED(CoCreateInstance(&CLSID_CUIAutomation, 0, CLSCTX_INPROC_SERVER, &IID_IUIAutomation, (void **)&u))) return 0;
    if (FAILED(IUIAutomation_GetFocusedElement(u, &e)) || !e) return 0;
    if (SUCCEEDED(IUIAutomationElement_GetCurrentPatternAs(e, UIA_TextPatternId, &IID_IUIAutomationTextPattern, (void **)&t)) && t) {
        if (SUCCEEDED(IUIAutomationTextPattern_GetSelection(t, &a)) && a) {
            IUIAutomationTextRangeArray_get_Length(a, &n);
            if (n && SUCCEEDED(IUIAutomationTextRangeArray_GetElement(a, 0, &r)) && r) {
                IUIAutomationTextRange_ExpandToEnclosingUnit(r, TextUnit_Character);
                if (SUCCEEDED(IUIAutomationTextRange_GetBoundingRectangles(r, &s)) && s) {
                    SafeArrayGetUBound(s, 1, &up);
                    if (up >= 3) { SafeArrayAccessData(s, (void **)&d); *x = d[0]; *y = d[1]; *h = d[3]; ok = *h > 0; SafeArrayUnaccessData(s); }
                    SafeArrayDestroy(s);
                }
                IUIAutomationTextRange_Release(r);
            }
            IUIAutomationTextRangeArray_Release(a);
        }
        IUIAutomationTextPattern_Release(t);
    }
    if (!ok) {                                                         /* no text cursor: under the box that has the focus, if it is one line high */
        RECT q; if (SUCCEEDED(IUIAutomationElement_get_CurrentBoundingRectangle(e, &q)) && q.bottom > q.top && q.bottom - q.top < 80) *x = q.left, *y = q.top, *h = q.bottom - q.top, ok = 1;
    }
    (void)moved; IUIAutomationElement_Release(e); return ok;
}
