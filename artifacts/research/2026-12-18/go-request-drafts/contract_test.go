package httpjson

import (
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

const good = "{\"Title\":\"Ω\",\"Pages\":2}"

func TestRejectedInputCanChangeTheDestination(t *testing.T) {
	for _, body := range []string{good + " {}", "{\"Title\":\"Ω\",\"Pages\":\"bad\"}", good + " !"} {
		dst := CreateBook{"existing", 3}
		req := httptest.NewRequest("POST", "/", strings.NewReader(body))
		err := DecodeJSON(httptest.NewRecorder(), req, &dst, 1024)
		if err == nil || dst.Title != "Ω" {
			t.Fatalf("expected partial write for %q, got %v, %v", body, dst, err)
		}
	}
}

func TestReadBook(t *testing.T) {
	for _, tc := range []struct {
		name, body string
		limit      int
		accept     bool
	}{
		{"empty", "", 256, false},
		{"null", "null", 256, false},
		{"omitted", "{\"Title\":\"Ω\"}", 256, false},
		{"blank", "{\"Title\":\"  \",\"Pages\":2}", 256, false},
		{"truncated", good[:len(good)-1], 256, false},
		{"wrong type", "{\"Title\":\"Ω\",\"Pages\":\"bad\"}", 256, false},
		{"second object", good + " {}", 256, false},
		{"trailing null", good + " null", 256, false},
		{"malformed tail", good + " !", 256, false},
		{"over budget", good + " ", len(good), false},
		{"exact bytes", good, len(good), true},
		{"padding", good + " \n", len(good) + 2, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			req := httptest.NewRequest("POST", "/", strings.NewReader(tc.body))
			got, err := readBook(httptest.NewRecorder(), req, int64(tc.limit))
			if tc.accept {
				if err != nil || got == nil || *got != (CreateBook{"Ω", 2}) {
					t.Fatalf("valid book changed: %v, %v", got, err)
				}
			} else if err == nil || got != nil {
				t.Fatalf("rejected draft escaped: %v, %v", got, err)
			}
			if tc.name == "over budget" {
				var size *http.MaxBytesError
				if !errors.As(err, &size) || size.Limit != int64(tc.limit) {
					t.Fatalf("lost byte-limit error: %v", err)
				}
			}
		})
	}
}
