package icu.giftia.xiyin;

import android.net.Uri;
import com.google.androidbrowserhelper.trusted.LauncherActivity;

public final class XiyinActivity extends LauncherActivity {
    @Override
    protected Uri getLaunchingUrl() {
        // The chat has a single entry point. Do not forward arbitrary intent URLs or extras.
        return Uri.parse(getString(R.string.start_url));
    }
}
