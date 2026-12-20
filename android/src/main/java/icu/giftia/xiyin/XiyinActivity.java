package icu.giftia.xiyin;

import android.net.Uri;
import com.google.androidbrowserhelper.trusted.LauncherActivity;

public final class XiyinActivity extends LauncherActivity {
    @Override
    protected Uri getLaunchingUrl() {
        // Only these two actions can select a panel. Keep the trusted origin fixed.
        Uri home = Uri.parse(getString(R.string.start_url));
        String action = getIntent().getAction();
        if ("icu.giftia.xiyin.OPEN_VOICE".equals(action)) {
            return home.buildUpon().fragment("voice").build();
        }
        if ("icu.giftia.xiyin.OPEN_BOOKS".equals(action)) {
            return home.buildUpon().fragment("books").build();
        }
        return home;
    }
}
