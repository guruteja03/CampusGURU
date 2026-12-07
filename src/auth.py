import streamlit as st


def init_auth_state():
    if "user" not in st.session_state:
        st.session_state.user = None
    if "google_oauth_url" not in st.session_state:
        st.session_state.google_oauth_url = None


def restore_session(supabase):
    """Restores persisted Supabase session across browser refreshes."""
    if st.session_state.user is None:
        try:
            session_res = supabase.auth.get_session()
            if session_res and session_res.user:
                st.session_state.user = session_res.user
        except Exception:
            pass


def handle_oauth_callback(supabase):
    """Exchanges Google OAuth ?code= using the persisted PKCE code_verifier."""
    if "error_description" in st.query_params:
        st.error(f"Google Sign-In Error: {st.query_params['error_description']}")
        st.query_params.clear()
        return

    if "code" in st.query_params and st.session_state.user is None:
        try:
            auth_res = supabase.auth.exchange_code_for_session(
                {"auth_code": st.query_params["code"]}
            )
            st.session_state.user = auth_res.user
            st.session_state.google_oauth_url = None
            st.query_params.clear()
            st.rerun()
        except Exception as e:
            st.error(f"OAuth callback error: {e}")
            st.query_params.clear()


def _get_google_oauth_url(supabase, redirect_url):
    if st.session_state.google_oauth_url is None:
        oauth_res = supabase.auth.sign_in_with_oauth(
            {
                "provider": "google",
                "options": {"redirect_to": redirect_url},
            }
        )
        st.session_state.google_oauth_url = oauth_res.url
    return st.session_state.google_oauth_url


def render_auth_screen(
    supabase, redirect_url="https://guruteja03-campusguru-app-q65ytv.streamlit.app/"
):
    """Renders the ZAY-G themed Login, Register, Reset, and Google Sign-In UI."""
    _, center_col, _ = st.columns([1, 1.4, 1])

    with center_col:
        st.markdown(
            """
            <div class="cg-hero" style="text-align: center; margin-top: 1.5rem;">
                <span class="cg-badge">RAG + Gemini Assistant</span>
                <h2 style="margin: 0; color: #1e1b4b;">🎓 CampusGURU</h2>
                <p style="margin: 6px 0 0 0; color: #334155; font-size: 14px;">
                    Sign in to access your personal college knowledge base.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Only generate a PKCE code_verifier once per session when there is no active ?code= callback
        if "code" not in st.query_params:
            try:
                oauth_url = _get_google_oauth_url(supabase, redirect_url)
                st.markdown(
                    f"""
                    <a href="{oauth_url}" target="_top" style="
                        display: block;
                        width: 100%;
                        text-align: center;
                        background: #FFFFFF;
                        color: #1E293B;
                        border: 1px solid #CBD5E1;
                        border-radius: 12px;
                        padding: 10px 16px;
                        font-weight: 600;
                        font-size: 15px;
                        text-decoration: none;
                        box-shadow: 0 2px 6px rgba(0,0,0,0.04);
                        margin-bottom: 6px;
                    ">🌐 Continue with Google</a>
                    """,
                    unsafe_allow_html=True,
                )
            except Exception as e:
                st.error(f"Google Sign-In setup error: {e}")

        st.markdown(
            "<p style='text-align:center; color:#64748b; font-size:13px; margin:10px 0;'>— or continue with email —</p>",
            unsafe_allow_html=True,
        )

        tab_login, tab_register, tab_reset = st.tabs(
            ["🔑 Login", "📝 Create Account", "🔄 Reset Password"]
        )

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="student@college.edu")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submitted = st.form_submit_button(
                    "Sign In", type="primary", use_container_width=True
                )

                if submitted:
                    if not email or not password:
                        st.warning("Please enter both email and password.")
                    else:
                        try:
                            res = supabase.auth.sign_in_with_password(
                                {"email": email, "password": password}
                            )
                            st.session_state.user = res.user
                            st.rerun()
                        except Exception as e:
                            st.error(f"Invalid credentials or login error: {e}")

        with tab_register:
            with st.form("register_form"):
                new_email = st.text_input("Email Address", placeholder="student@college.edu")
                new_password = st.text_input(
                    "Create Password (min 6 chars)", type="password", placeholder="••••••••"
                )
                confirm_password = st.text_input(
                    "Confirm Password", type="password", placeholder="••••••••"
                )
                reg_submitted = st.form_submit_button(
                    "Create Account", type="primary", use_container_width=True
                )

                if reg_submitted:
                    if not new_email or not new_password:
                        st.warning("Please fill in all fields.")
                    elif new_password != confirm_password:
                        st.error("Passwords do not match.")
                    elif len(new_password) < 6:
                        st.warning("Password must be at least 6 characters.")
                    else:
                        try:
                            supabase.auth.sign_up(
                                {"email": new_email, "password": new_password}
                            )
                            st.success("Account created! Switch to the Login tab to sign in.")
                        except Exception as e:
                            st.error(f"Registration failed: {e}")

        with tab_reset:
            with st.form("reset_form"):
                reset_email = st.text_input("Registered Email", placeholder="student@college.edu")
                reset_submitted = st.form_submit_button(
                    "Send Password Reset Link", use_container_width=True
                )

                if reset_submitted:
                    if not reset_email:
                        st.warning("Please enter your registered email.")
                    else:
                        try:
                            supabase.auth.reset_password_for_email(reset_email)
                            st.success("Password reset link sent to your email!")
                        except Exception as e:
                            st.error(f"Could not send reset link: {e}")


def require_auth(supabase):
    """Blocks main app execution until the user logs in."""
    init_auth_state()
    restore_session(supabase)
    handle_oauth_callback(supabase)

    if st.session_state.user is None:
        render_auth_screen(supabase)
        st.stop()

    return st.session_state.user


def logout_user(supabase):
    """Signs out the user and clears session state."""
    supabase.auth.sign_out()
    st.session_state.user = None
    st.session_state.google_oauth_url = None
    st.session_state.messages = []
    st.session_state.current_session_id = None
    st.rerun()